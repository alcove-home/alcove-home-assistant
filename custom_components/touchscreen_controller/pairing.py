"""Authenticated screen-code onboarding; advertisements are never credentials."""
import asyncio
import base64
import hashlib
import json
import ipaddress
import re
from uuid import uuid4
from aioesphomeapi import APIClient, TextSensorInfo, TextSensorState, UserServiceArgType
from .discovery import normalize_mac, Candidate, authenticated_model


async def pairing_exchange(config, session, *, request=False, owner_key=None, client_factory=APIClient):
    if not re.fullmatch(r'[0-9a-f]{32}',session):raise ValueError('Invalid session')
    nonce=uuid4().hex
    client=client_factory(config['host'],6053,'',noise_psk=config['noise_psk'],expected_name=config['display_id'])
    try:
        async with asyncio.timeout(12):
            await client.connect(login=True)
            info=await client.device_info()
            if info.name!=config['display_id'] or normalize_mac(info.mac_address)!=config['expected_mac']:
                raise ValueError('Device identity mismatch')
            if authenticated_model(info)!=config.get('hardware_model','bedroom_p4'):
                raise ValueError('Hardware model mismatch')
            entities,services=await client.list_entities_services()
            matches=[s for s in services if s.name=='alcove_pair_v1' and len(s.args)==1 and s.args[0].name=='payload' and s.args[0].type==UserServiceArgType.STRING]
            sensors=[e for e in entities if isinstance(e,TextSensorInfo) and e.object_id=='alcove_pairing_state']
            if len(matches)!=1 or len(sensors)!=1:raise ValueError('Unsupported pairing protocol')
            for name in ('controller_frame_v1','controller_design_v6','controller_context_v2'):
                if len([s for s in services if s.name==name and len(s.args)==1 and s.args[0].name=='payload' and s.args[0].type==UserServiceArgType.STRING])!=1:
                    raise ValueError('Unsupported renderer')
            result=asyncio.get_running_loop().create_future()
            def state(value):
                if isinstance(value,TextSensorState) and value.key==sensors[0].key and value.state.startswith(nonce+':'+session+':') and not result.done():
                    status=value.state[len(nonce)+len(session)+2:]
                    if status in ('pending','approved','declined','owned','idle','unavailable','storage_error'):result.set_result(status)
            client.subscribe_states(state)
            payload={'op':'request' if request else 'status','session':session,'nonce':nonce}
            if request:
                key=base64.b64decode(owner_key or '',validate=True)
                if len(key)!=32 or not any(key):raise ValueError('Invalid owner key')
                payload['owner_key']=key.hex()
            await client.execute_service(matches[0],{'payload':json.dumps(payload,separators=(',',':'))})
            return await result
    finally:
        async with asyncio.timeout(2):await client.disconnect()


def local_host(value):
    """Accept a local address or DNS hostname, never a URL or embedded credential."""
    host=value.strip() if isinstance(value,str) else ''
    try:
        ip=ipaddress.ip_address(host)
    except ValueError:
        if not re.fullmatch(r"(?=.{1,253}$)[a-zA-Z0-9](?:[a-zA-Z0-9.-]*[a-zA-Z0-9])?",host):
            raise ValueError('Invalid host')
        if any(not label or len(label)>63 or label.startswith('-') or label.endswith('-') for label in host.split('.')):
            raise ValueError('Invalid host')
        return host.lower()
    if not ip.is_private or ip.is_loopback or ip.is_multicast or ip.is_unspecified:
        raise ValueError('Invalid local address')
    return str(ip)


async def identify_pairing_device(host, key, *, client_factory=APIClient):
    """Learn identity only after authenticating with the physical screen code."""
    host=local_host(host)
    client=client_factory(host,6053,'',noise_psk=key)
    try:
        async with asyncio.timeout(12):
            await client.connect(login=True)
            info=await client.device_info()
            if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,47}',info.name):
                raise ValueError('Invalid device name')
            return Candidate(host,info.name,normalize_mac(info.mac_address),'srp-code-v2',authenticated_model(info))
    finally:
        async with asyncio.timeout(2):await client.disconnect()
