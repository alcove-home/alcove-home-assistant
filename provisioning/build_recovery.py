"""Local recovery shared by square and portrait product builds."""
from pathlib import Path

def augment(c, Lambda):
    root=Path(__file__).resolve().parent
    c['esphome']['includes'] += ['<esp_heap_caps.h>',str(root/'recovery_ui.h')]
    boot=c['esphome']['on_boot']['then']
    # PSRAM is already initialized at -100. ESPHome otherwise restricts plain
    # std::string allocations to scarce internal RAM even with 8MB PSRAM.
    boot.insert(0,{'lambda':Lambda('heap_caps_malloc_extmem_enable(4096);auto &store=alcove_display::DesignStore::instance();store.begin(millis());ESP_LOGW("alcove_recovery","mode=%s failed_starts=%u",store.recovery?"recovery":"normal",store.failures);')})
    for step in boot:
        if 'lambda' in step and 'std::string cached=' in str(step['lambda']):
            step['lambda']=Lambda('if(alcove_display::DesignStore::instance().recovery)return;alcove_display::DesignStore::instance().restoring=true;struct RestoreGuard{~RestoreGuard(){alcove_display::DesignStore::instance().restoring=false;}} restore_guard;\n'+str(step['lambda'])+'\nalcove_display::DesignStore::instance().restoring=false;')
    height=480 if c.get('alcove_discovery',{}).get('model')=='kitchen_s3' else 800
    # Square applies its profile after pairing(); use display dimensions instead.
    if c.get('display',[{}])[0].get('dimensions',{}).get('height')==480:height=480
    boot.append({'lambda':Lambda(f'if(alcove_display::DesignStore::instance().recovery){{alcove_setup::UI::instance().visible=false;lv_obj_add_flag(alcove_setup::UI::instance().overlay,LV_OBJ_FLAG_HIDDEN);alcove_setup::RecoveryUI::instance().show({height},id(design_font_22)->get_lv_font());}}')})
    for script in c['script']:
        if script.get('id')=='render_design':
            for step in script['then']:
                if 'lambda' in step:step['lambda']=Lambda('if(alcove_display::DesignStore::instance().recovery)return;\n'+str(step['lambda']))
    for action in c['api']['actions']:
        if action['action'] in ('controller_design_v6','controller_design_chunk_v6'):
            # HA cannot inadvertently resend the same crashing design in recovery.
            action['then'].insert(0,{'if':{'condition':{'lambda':Lambda('return alcove_display::DesignStore::instance().recovery;')},'then':[{'lambda':Lambda('id(design_accepted)=false;')}],'else':action['then'][:]}})
            del action['then'][1:]
    c['interval'].append({'interval':'1s','then':[{'lambda':Lambda('auto &store=alcove_display::DesignStore::instance();bool checking=store.failures||store.trial;bool healthy=store.healthy(millis(),id(saved_design));if(checking&&healthy)ESP_LOGW("alcove_recovery","Healthy display; layout confirmed");alcove_setup::RecoveryUI::instance().tick();')}]})
