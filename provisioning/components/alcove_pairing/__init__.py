"""Bounded SRP6a onboarding transport for the Alcove product."""
import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components.esp32 import include_builtin_idf_component, add_idf_sdkconfig_option, require_mbedtls_sha512, get_esp32_variant
from esphome.components import socket
from esphome.const import CONF_ID
DEPENDENCIES = ['esp32', 'network']
AUTO_LOAD = ['json']
ns = cg.esphome_ns.namespace('alcove_pairing')
AlcovePairing = ns.class_('AlcovePairing', cg.Component)
CONFIG_SCHEMA = cv.Schema({cv.GenerateID():cv.declare_id(AlcovePairing)}).extend(cv.COMPONENT_SCHEMA)
FINAL_VALIDATE_SCHEMA = socket.consume_sockets(5, 'alcove_pairing', socket.SocketType.TCP)
async def to_code(config):
    # Large S3 UI functions must keep Xtensa literal pools near their code.
    if get_esp32_variant() == 'ESP32S3':
        cg.add_cxx_build_flag('-mtext-section-literals')
    include_builtin_idf_component('protocomm')
    include_builtin_idf_component('esp_http_server')
    require_mbedtls_sha512()
    add_idf_sdkconfig_option('CONFIG_ESP_PROTOCOMM_SUPPORT_SECURITY_VERSION_2', True)
    add_idf_sdkconfig_option('CONFIG_ESP_PROTOCOMM_SUPPORT_SECURITY_VERSION_0', False)
    add_idf_sdkconfig_option('CONFIG_ESP_PROTOCOMM_SUPPORT_SECURITY_VERSION_1', False)
    add_idf_sdkconfig_option('CONFIG_MBEDTLS_GCM_C', True)
    var=cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var,config)
