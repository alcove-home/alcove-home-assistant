"""Replaces the compiled placeholder Wi-Fi network with a random one before Wi-Fi starts."""
import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.const import CONF_ID
DEPENDENCIES = ['wifi']
ns = cg.global_ns.namespace('alcove_setup')
AlcoveWifiLock = ns.class_('AlcoveWifiLock', cg.Component)
CONFIG_SCHEMA = cv.Schema({cv.GenerateID(): cv.declare_id(AlcoveWifiLock)}).extend(cv.COMPONENT_SCHEMA)
async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
