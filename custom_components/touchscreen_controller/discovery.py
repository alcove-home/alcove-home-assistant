"""Untrusted discovery hints; only encrypted API verification can move an entry."""
import asyncio
from dataclasses import dataclass
import ipaddress
import re
from aioesphomeapi import APIClient, UserServiceArgType

SERVICE='_alcove._tcp.local.'
MODELS={'bedroom_p4':'portrait','kitchen_s3':'square'}

def authenticated_model(info):
    """Project metadata comes from the authenticated native API, never mDNS."""
    project=getattr(info,'project_name','') or ''
    if project in ('alcove.square-s3','alcove.square-s3-ws4'):return 'kitchen_s3'
    if project in ('','alcove.portrait-p4','alcove.portrait-p4-v3'):return 'bedroom_p4'
    raise ValueError('Unsupported authenticated hardware profile')

def firmware_target(info):
    """The firmware line to offer. Some hardware needs its own build but shares a model's design."""
    project=getattr(info,'project_name','')
    if project=='alcove.portrait-p4-v3':return 'bedroom_p4_v3'
    if project=='alcove.square-s3-ws4':return 'kitchen_s3_ws4'
    return authenticated_model(info)

def normalize_mac(value):
    if not isinstance(value,str): raise ValueError('Invalid device identity')
    result=value.replace(':','').replace('-','').lower()
    if not re.fullmatch(r'[0-9a-f]{12}',result) or result=='0'*12:
        raise ValueError('Invalid device identity')
    return result

@dataclass(frozen=True)
class Candidate:
    host:str
    node:str
    mac:str
    bootstrap:str="manual-key-lab"
    model:str="bedroom_p4"

def candidate_from_info(info):
    if info.type!=SERVICE or info.port!=6053: raise ValueError('Unsupported service')
    props=info.properties
    if props.get('model') not in MODELS or props.get('protocol')!='6' or props.get('bootstrap') not in ('manual-key-lab','srp-code-v2'):
        raise ValueError('Unsupported device')
    node=props.get('node','')
    if not isinstance(node,str) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,47}',node):raise ValueError('Invalid node')
    ip=ipaddress.ip_address(info.host)
    if not ip.is_private or ip.is_loopback or ip.is_multicast or ip.is_unspecified:raise ValueError('Invalid local address')
    return Candidate(info.host,node,normalize_mac(props.get('mac')),props['bootstrap'],props['model'])

async def verify_device(config, expected_mac=None, client_factory=APIClient):
    """Probe with existing Noise credentials; no commands, assignments or design writes."""
    client=client_factory(config['host'],6053,'',noise_psk=config['noise_psk'],expected_name=config['display_id'])
    try:
        async with asyncio.timeout(10):
            await client.connect(login=True)
            info=await client.device_info()
            if info.name!=config['display_id']:raise ValueError('Device name mismatch')
            if authenticated_model(info)!=config.get('hardware_model','bedroom_p4'):raise ValueError('Hardware model mismatch')
            mac=normalize_mac(info.mac_address)
            if expected_mac and mac!=normalize_mac(expected_mac):raise ValueError('Device identity mismatch')
            _,services=await client.list_entities_services()
            for name in ('controller_frame_v1','controller_design_v6','controller_context_v2'):
                matches=[s for s in services if s.name==name and len(s.args)==1 and s.args[0].name=='payload' and s.args[0].type==UserServiceArgType.STRING]
                if len(matches)!=1:raise ValueError('Unsupported controller protocol')
            return mac
    finally:
        async with asyncio.timeout(2):
            await client.disconnect()
