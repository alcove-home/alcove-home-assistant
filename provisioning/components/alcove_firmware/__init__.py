"""Signed, owner-authorized firmware transfer over the existing encrypted API."""
import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components.esp32 import include_builtin_idf_component,add_idf_sdkconfig_option
from esphome.const import CONF_ID
DEPENDENCIES=['esp32','api','lvgl']
AUTO_LOAD=['json']
ns=cg.esphome_ns.namespace('alcove_firmware')
FirmwareService=ns.class_('FirmwareService',cg.Component)
CONFIG_SCHEMA=cv.Schema({cv.GenerateID():cv.declare_id(FirmwareService)}).extend(cv.COMPONENT_SCHEMA)
async def to_code(config):
 include_builtin_idf_component('app_update')
 # This component owns the health gate; ESPHome must not confirm the image at arch_init.
 add_idf_sdkconfig_option('CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE',True)
 add_idf_sdkconfig_option('CONFIG_MBEDTLS_ECDSA_C',True)
 add_idf_sdkconfig_option('CONFIG_MBEDTLS_ECP_DP_SECP256R1_ENABLED',True)
 cg.add_define('USE_OTA_ROLLBACK')
 var=cg.new_Pvariable(config[CONF_ID]);await cg.register_component(var,config)
