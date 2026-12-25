"""Five-character SRP6a authentication; short codes never become Noise keys."""
import asyncio
import base64
import hmac
import json
import re
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from .pairing import local_host
from .vendor.srp6a import Srp6a

ALPHABET='23456789ABCDEFGHJKLMNPQRSTUVWXYZ'

def normalize_code(value):
    code=value.strip().upper() if isinstance(value,str) else ''
    if len(code)!=5 or any(ch not in ALPHABET for ch in code):
        raise ValueError('Enter the five characters shown on the display')
    return code

def decode(value,size=None,maximum=None):
    if not isinstance(value,str) or not re.fullmatch('[0-9a-f]+',value) or len(value)%2:
        raise ValueError('Invalid pairing response')
    if size is not None and len(value)!=size*2:raise ValueError('Invalid response size')
    if maximum is not None and len(value)>maximum*2:raise ValueError('Invalid response size')
    return bytes.fromhex(value)

async def short_code_exchange(host,code,*,exchange=None):
    host=local_host(host);code=normalize_code(code)
    ctx=await asyncio.to_thread(Srp6a,'alcove',code)
    async def handshake(post):
        _,A=ctx.start_authentication()
        start=await post({'op':'start','A':A.hex()})
        session=start.get('session','')
        if not re.fullmatch('[0-9a-f]{32}',session):raise ValueError('Pairing unavailable or code exhausted')
        salt=decode(start.get('salt'),16);B=decode(start.get('B'),maximum=384)
        proof=await asyncio.to_thread(ctx.process_challenge,salt,B)
        if proof is None:raise ValueError('Invalid peer key')
        result=await post({'op':'proof','session':session,'proof':proof.hex()})
        peer_proof=decode(result.get('proof'),64)
        if not hmac.compare_digest(ctx.H_AMK,peer_proof):raise ValueError('Incorrect pairing code or peer')
        ctx.verify_session(peer_proof)
        key=ctx.get_session_key()
        if key is None:raise ValueError('Unauthenticated peer')
        nonce=decode(result.get('nonce'),12);ciphertext=decode(result.get('key'),48)
        bootstrap=AESGCM(key[:32]).decrypt(nonce,ciphertext,('alcove-pair-v2:'+session).encode())
        if len(bootstrap)!=32 or not any(bootstrap):raise ValueError('Invalid bootstrap key')
        return base64.b64encode(bootstrap).decode('ascii'),session
    async with asyncio.timeout(25):
        if exchange is not None:return await handshake(exchange)
        import aiohttp
        address=f'[{host}]' if ':' in host else host
        async with aiohttp.ClientSession(trust_env=False,timeout=aiohttp.ClientTimeout(total=15)) as client:
            async def post(payload):
                async with client.post(f'http://{address}:6054/alcove-pair',json=payload,allow_redirects=False) as response:
                    if response.status!=200:raise ValueError('Pairing transport unavailable')
                    chunks=[];size=0
                    async for chunk in response.content.iter_chunked(1024):
                        size+=len(chunk)
                        if size>2048:raise ValueError('Oversized pairing response')
                        chunks.append(chunk)
                    data=b''.join(chunks)
                    if len(data)>2048:raise ValueError('Oversized pairing response')
                    result=json.loads(data)
                    if not isinstance(result,dict):raise ValueError('Invalid pairing response')
                    return result
            return await handshake(post)
