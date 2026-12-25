"""Entity picker setup and live options."""
import voluptuous as vol
import asyncio
import base64
import binascii
import secrets
import time
from uuid import uuid4
from copy import deepcopy
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from aioesphomeapi.core import InvalidEncryptionKeyAPIError
from .protocol import DOMAIN, SLOTS, validate_config
from .discovery import Candidate, candidate_from_info, verify_device
from .pairing import pairing_exchange, identify_pairing_device, local_host
from .short_pairing import normalize_code, short_code_exchange

def schema(values, identity=True):
    fields = {}
    if identity:
        fields[vol.Required('host', default=values.get('host', ''))] = str
        fields[vol.Required('noise_psk', default=values.get('noise_psk', ''))] = selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))
        fields[vol.Required('display_id', default=values.get('display_id', 'bedroom-prototype'))] = str
    for slot in SLOTS:
        fields[vol.Required(slot, default=values.get(slot, vol.UNDEFINED))] = selector.EntitySelector(selector.EntitySelectorConfig(domain='light'))
        fields[vol.Optional(f'{slot}_label', default=values.get(f'{slot}_label', ''))] = selector.TextSelector()
    return vol.Schema(fields)

# Long enough for the display's two-minute approval window plus its restart afterwards.
APPROVAL_WAIT_S=180
APPROVAL_POLL_S=3
DISPLAY_EXPIRY_S=115


class ControllerFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1
    _approval=None

    async def async_step_zeroconf(self, discovery_info):
        try:
            found=candidate_from_info(discovery_info)
        except (ValueError, TypeError, AttributeError):
            return self.async_abort(reason='unsupported_discovery')
        # An advertisement is a hint, never proof of ownership or identity.
        for entry in self._async_current_entries():
            if entry.data.get('display_id')!=found.node:
                continue
            if not entry.data.get('expected_mac'):
                return self.async_abort(reason='identity_unverified')
            if entry.data['host']==found.host and entry.data['expected_mac']==found.mac:
                return self.async_abort(reason='already_configured')
            try:
                await verify_device(dict(entry.data,host=found.host),entry.data['expected_mac'])
            except InvalidEncryptionKeyAPIError:
                self._note_reset_display(entry,found)
                return self.async_abort(reason='cannot_authenticate')
            except Exception:
                return self.async_abort(reason='cannot_authenticate')
            if found.mac!=entry.data['expected_mac']:
                return self.async_abort(reason='cannot_authenticate')
            if entry.data['host']!=found.host:
                self.hass.config_entries.async_update_entry(entry,data=dict(entry.data,host=found.host))
            return self.async_abort(reason='already_configured')
        await self.async_set_unique_id(found.node)
        self._abort_if_unique_id_configured()
        self._discovery=found
        self.context['title_placeholders']={'name':found.node}
        if found.bootstrap=="srp-code-v2":return await self.async_step_pair_code()
        return await self.async_step_user()

    def _note_reset_display(self,entry,found):
        """A display that was reset and also moved can't be reached at its saved address,
        so Home Assistant never learns it needs pairing again. Its advertisement is only a
        hint: remember the address for Pair again, where the code on its screen and the
        saved MAC still have to match before anything changes."""
        if found.bootstrap!='srp-code-v2' or found.mac!=entry.data['expected_mac']:
            return
        if getattr(getattr(entry,'state',None),'value',None)=='loaded':
            return
        self.hass.data.setdefault(DOMAIN,{}).setdefault('reset_hosts',{})[entry.entry_id]=found.host
        entry.async_start_reauth(self.hass)

    async def async_step_reauth(self, entry_data):
        """The display no longer accepts its key. Pairing again needs its code and Approve on the display."""
        entry=self._get_reauth_entry()
        if not entry.data.get('expected_mac'):
            return self.async_abort(reason='identity_unverified')
        self._reauth=entry
        hints=getattr(self.hass,'data',{}).get(DOMAIN,{}).get('reset_hosts',{})
        host=hints.get(getattr(entry,'entry_id',None),entry.data['host'])
        self._discovery=Candidate(host,entry.data['display_id'],entry.data['expected_mac'],'srp-code-v2',entry.data.get('hardware_model','bedroom_p4'))
        return await self.async_step_pair_code()

    async def async_step_pair_code(self, user_input=None):
        errors={}
        if user_input is not None:
            found=self._discovery
            try:
                code=normalize_code(user_input.get('pairing_code',''))
            except ValueError:
                errors['pairing_code']='invalid_pairing_code'
            if not errors:
                try:
                    key,session=await short_code_exchange(found.host,code)
                except Exception:
                    errors['base']='cannot_authenticate'
                if errors:
                    return self.async_show_form(step_id='pair_code',data_schema=vol.Schema({vol.Required('pairing_code'):selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))}),errors=errors)
                config={'host':found.host,'display_id':found.node,'expected_mac':found.mac,
                        'noise_psk':key,'hardware_model':getattr(found,'model','bedroom_p4'),'bed':'','hall':'','onboarding':'srp-code-v2'}
                owner_key=base64.b64encode(secrets.token_bytes(32)).decode("ascii")
                try:
                    status=await pairing_exchange(config,session,request=True,owner_key=owner_key)
                    if status!='pending':errors['base']='pairing_not_ready'
                except Exception:
                    errors['base']='cannot_authenticate'
                if not errors:
                    self._pair_bootstrap=config;self._pair_config=dict(config,noise_psk=owner_key);self._pair_session=session
                    return await self.async_step_pair_confirm()
        return self.async_show_form(step_id='pair_code',data_schema=vol.Schema({
            vol.Required('pairing_code'):selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))}),errors=errors)

    async def _ask_display(self,config):
        try:
            return await pairing_exchange(config,self._pair_session)
        except Exception:
            return None

    async def _wait_for_approval(self):
        """Ask the display until it answers. Failed connections are expected while it restarts."""
        started=time.monotonic();deadline=started+APPROVAL_WAIT_S
        while time.monotonic()<deadline:
            # Until approved the display only accepts the setup key. The owner key starts
            # working after its restart, so that alone proves the approval took effect.
            status=await self._ask_display(self._pair_bootstrap)
            if status in (None,'approved'):
                if await self._ask_display(self._pair_config)=='approved':return 'approved'
            elif status!='pending':
                # The display reports a request that timed out the same way as a declined one.
                return 'expired' if status=='declined' and time.monotonic()-started>=DISPLAY_EXPIRY_S else 'declined'
            await asyncio.sleep(APPROVAL_POLL_S)
        return 'expired'

    async def async_step_pair_confirm(self,user_input=None):
        # No button here: someone moving quickly can't press one too early.
        if self._approval is None:
            self._approval=self.hass.async_create_task(self._wait_for_approval())
        if not self._approval.done():
            return self.async_show_progress(step_id='pair_confirm',progress_action='approve_on_display',progress_task=self._approval)
        answer=self._approval.result();self._approval=None
        if answer=='approved':
            self._pair_verified=True
            return self.async_show_progress_done(next_step_id='name')
        return self.async_show_progress_done(next_step_id='pair_declined' if answer=='declined' else 'pair_expired')

    async def async_step_pair_declined(self,user_input=None):
        return self.async_abort(reason='pairing_declined')

    async def async_step_pair_expired(self,user_input=None):
        return self.async_abort(reason='pairing_expired')

    def async_remove(self):
        if self._approval is not None:
            self._approval.cancel()

    async def async_step_name(self,user_input=None):
        if not getattr(self,'_pair_verified',False) or not getattr(self,'_pair_config',None):
            return self.async_abort(reason='pairing_expired')
        if getattr(self,'_reauth',None) is not None:
            # Only the key changes; the display keeps its name, layout and assignments.
            key=self._pair_config['noise_psk'];host=self._pair_config['host'];self._pair_config=None;self._pair_verified=False
            updates={'noise_psk':key}
            if host!=self._reauth.data['host']:
                updates['host']=host
            getattr(self.hass,'data',{}).get(DOMAIN,{}).get('reset_hosts',{}).pop(getattr(self._reauth,'entry_id',None),None)
            return self.async_update_reload_and_abort(self._reauth,data_updates=updates,reason='reauth_successful')
        self._abort_if_unique_id_configured()
        errors={}
        if user_input is not None:
            name=user_input.get('display_name','').strip()
            if not name or len(name)>64 or any(ord(c)<32 or ord(c)==127 for c in name):
                errors['display_name']='invalid_name'
            else:
                data=self._pair_config;self._pair_config=None;self._pair_verified=False
                return self.async_create_entry(title=name,data=data)
        return self.async_show_form(step_id='name',data_schema=vol.Schema({vol.Required('display_name',default=''):str}),errors=errors)

    async def async_step_user(self, user_input=None):
        errors = {}
        discovered=getattr(self,'_discovery',None)
        if discovered is None:
            return await self.async_step_manual_pair(user_input)
        if user_input is not None:
            user_input=dict(user_input)
            errors = validate_config(user_input, self.hass.states.get)
            try:
                key = base64.b64decode(user_input.get('noise_psk', ''), validate=True)
                if len(key) != 32 or not any(key):
                    errors['noise_psk'] = 'invalid_key'
            except (ValueError, binascii.Error):
                errors['noise_psk'] = 'invalid_key'
            if not user_input.get('host', '').strip():
                errors['host'] = 'invalid_host'
            if not errors:
                if discovered and (user_input['display_id']!=discovered.node or user_input['host']!=discovered.host):
                    errors['base']='cannot_authenticate'
                else:
                    try:
                        user_input['hardware_model']=getattr(discovered,'model','bedroom_p4')
                        user_input['expected_mac']=await verify_device(user_input,discovered.mac if discovered else None)
                    except Exception:
                        errors['base']='cannot_authenticate'
            if not errors:
                await self.async_set_unique_id(user_input['display_id'])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=user_input['display_id'], data=user_input)
        return self.async_show_form(step_id='user', data_schema=schema(user_input or ({'host':discovered.host,'display_id':discovered.node} if discovered else {})), errors=errors)

    async def async_step_manual_pair(self, user_input=None):
        errors={}
        host=''
        if user_input is not None:
            try:
                host=local_host(user_input.get('host',''))
            except ValueError:
                errors['host']='invalid_host'
            try:
                code=normalize_code(user_input.get('pairing_code',''))
            except ValueError:
                errors['pairing_code']='invalid_pairing_code'
            if not errors:
                try:
                    key,session=await short_code_exchange(host,code)
                    found=await identify_pairing_device(host,key)
                except Exception:
                    errors['base']='cannot_authenticate'
                else:
                    await self.async_set_unique_id(found.node)
                    self._abort_if_unique_id_configured()
                    self._discovery=found
                    config={'host':found.host,'display_id':found.node,'expected_mac':found.mac,'noise_psk':key,'hardware_model':getattr(found,'model','bedroom_p4'),'bed':'','hall':'','onboarding':'srp-code-v2'}
                    owner_key=base64.b64encode(secrets.token_bytes(32)).decode('ascii')
                    try:
                        status=await pairing_exchange(config,session,request=True,owner_key=owner_key)
                    except Exception:
                        errors['base']='cannot_authenticate'
                    else:
                        if status=='pending':
                            self._pair_bootstrap=config;self._pair_config=dict(config,noise_psk=owner_key);self._pair_session=session
                            return await self.async_step_pair_confirm()
                        errors['base']='pairing_not_ready'
        return self.async_show_form(step_id='manual_pair',data_schema=vol.Schema({
            vol.Required('host',default=host):str,
            vol.Required('pairing_code'):selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))}),errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return ControllerOptions()

class ControllerOptions(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        values = dict(self.config_entry.data) | dict(self.config_entry.options)
        errors = {}
        if user_input is not None:
            errors = validate_config(values | user_input, self.hass.states.get)
            if not errors:
                options = dict(self.config_entry.options) | user_input
                if 'design' in options:
                    design = deepcopy(options['design'])
                    for slot in design['slots']:
                        slot['label'] = options.get(slot['id'] + '_label', '')
                    options['design'] = design
                    options['design_revision'] = uuid4().hex
                return self.async_create_entry(title='', data=options)
        return self.async_show_form(step_id='init', data_schema=schema(user_input or values, False), errors=errors)
