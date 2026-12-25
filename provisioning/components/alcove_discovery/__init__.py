"""Alcove-only mDNS advertisement for ESP-IDF product firmware."""
import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components.esp32 import add_idf_component, add_idf_sdkconfig_option
from esphome.components import socket
from esphome.const import CONF_ID
DEPENDENCIES = ['esp32', 'network']
ns = cg.esphome_ns.namespace('alcove_discovery')
AlcoveDiscovery = ns.class_('AlcoveDiscovery', cg.Component)
CONFIG_SCHEMA = cv.Schema({cv.GenerateID(): cv.declare_id(AlcoveDiscovery),
    cv.Optional('model', default='bedroom_p4'): cv.one_of('bedroom_p4','kitchen_s3')}).extend(cv.COMPONENT_SCHEMA)
FINAL_VALIDATE_SCHEMA = socket.consume_sockets(2, 'alcove_discovery', socket.SocketType.UDP)
async def to_code(config):
    add_idf_component(name='espressif/mdns', ref='1.12.0')
    add_idf_sdkconfig_option('CONFIG_MDNS_ENABLE_BROWSE', False)
    add_idf_sdkconfig_option('CONFIG_MDNS_ENABLE_CONSOLE_CLI', False)
    var = cg.new_Pvariable(config[CONF_ID])
    cg.add(var.set_model(config['model']))
    await cg.register_component(var, config)
