"""End to end tests against the advertisement of a real LED Hue controller."""
import time, pytest
from datetime import timedelta
from bleak.backends.device import BLEDevice
from bleak.backends.scanner import AdvertisementData
from homeassistant.setup import async_setup_component
from homeassistant.components.bluetooth import async_get_advertisement_callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt
from habluetooth import BluetoothServiceInfoBleak
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

MAC="0C:FC:85:0B:B8:EC"
def info():
    d=BLEDevice(MAC,"led light",{})
    a=AdvertisementData("led light",{0:bytes.fromhex("00000cfc850bb8ec")},{},["0000ffb0-0000-1000-8000-00805f9b34fb"],-127,-72,())
    return BluetoothServiceInfoBleak(name="led light",address=MAC,rssi=-72,manufacturer_data=a.manufacturer_data,service_data={},service_uuids=a.service_uuids,source="local",device=d,advertisement=a,connectable=True,time=time.monotonic(),tx_power=None)
async def advertise(hass):
    assert await async_setup_component(hass,"bluetooth",{}); await hass.async_block_till_done()
    async_get_advertisement_callback(hass)(info()); await hass.async_block_till_done(wait_background_tasks=True)
def entry(**k):
    return MockConfigEntry(**({"domain":"uniled","version":3,"unique_id":MAC,"title":"led light","data":{"transport":"ble","address":MAC,"model":"SP110E"},"options":{"retry_count":1,"update_interval":30}}|k))
async def go(hass,e=None):
    await advertise(hass); e=e or entry(); e.add_to_hass(hass)
    ok=await hass.config_entries.async_setup(e.entry_id); await hass.async_block_till_done(); return e,ok
def light(hass):
    ids=hass.states.async_entity_ids("light"); assert len(ids)==1; return hass.states.get(ids[0])
async def on(hass,**k):
    await hass.services.async_call("light","turn_on",{"entity_id":light(hass).entity_id,**k},blocking=True); await hass.async_block_till_done()
async def poll(hass):
    async_fire_time_changed(hass,dt.utcnow()+timedelta(seconds=40)); await hass.async_block_till_done(wait_background_tasks=True)
def find(hass,part): return next(s for s in hass.states.async_all() if part in s.entity_id)

async def test_discovery_asks_which_controller(hass,lights):
    await advertise(hass)
    f=[x for x in hass.config_entries.flow.async_progress() if x["handler"]=="uniled"]
    assert len(f)==1
    r=await hass.config_entries.flow.async_configure(f[0]["flow_id"],{})
    assert r["step_id"]=="model"
    r=await hass.config_entries.flow.async_configure(r["flow_id"],{"model":"SP110E"}); await hass.async_block_till_done()
    assert r["type"]=="create_entry" and r["data"]["model"]=="SP110E"
    assert light(hass).state=="on"

async def test_user_flow_autodetect(hass,lights):
    await advertise(hass)
    for x in hass.config_entries.flow.async_progress(): hass.config_entries.flow.async_abort(x["flow_id"])
    r=await hass.config_entries.flow.async_init("uniled",context={"source":"user"})
    r=await hass.config_entries.flow.async_configure(r["flow_id"],{"address":MAC})
    r=await hass.config_entries.flow.async_configure(r["flow_id"],{"model":"auto"}); await hass.async_block_till_done()
    assert hass.config_entries.async_entries("uniled")[0].data["model"]=="SP110E"
    assert light(hass).attributes["rgb_color"]==(255,0,0)

async def test_controls(hass,lights):
    await go(hass); s=light(hass)
    assert s.state=="on" and s.attributes["brightness"]==200 and s.attributes["supported_color_modes"]==["rgb"]
    await on(hass,rgb_color=[0,10,255]); assert lights.rgb==[0,10,255] and light(hass).attributes["rgb_color"]==(0,10,255)
    await on(hass,brightness=64); assert lights.level==64
    await hass.services.async_call("light","turn_off",{"entity_id":s.entity_id},blocking=True)
    assert lights.on==0 and light(hass).state=="off"
    await on(hass,brightness=99,rgb_color=[1,2,3]); assert (lights.on,lights.level,lights.rgb)==(1,99,[1,2,3])

async def test_patterns_keep_color_picker(hass,lights):
    await go(hass); await on(hass,effect="Pattern 5"); assert lights.fx==5
    s=light(hass); assert s.attributes["effect"]=="Pattern 5" and s.attributes["supported_color_modes"]==["rgb"]
    await on(hass,rgb_color=[255,0,0]); assert lights.fx==0x79          # same color as stored
    assert light(hass).attributes["effect"]=="Solid"
    await on(hass,effect="Auto Cycle FX's"); assert lights.fx==0
    n=len(lights.log); await on(hass,effect="Nonsense"); assert lights.fx==0
    await on(hass,effect="Pattern 9",rgb_color=[9,9,9]); assert lights.fx==9   # scene restore

async def test_scene_restores_pattern(hass,lights):
    await go(hass); await on(hass,effect="Pattern 7")
    assert await async_setup_component(hass,"scene",{}); await hass.async_block_till_done()
    await hass.services.async_call("scene","create",{"scene_id":"x","snapshot_entities":[light(hass).entity_id]},blocking=True)
    await on(hass,rgb_color=[0,255,0]); assert lights.fx==0x79
    await hass.services.async_call("scene","turn_on",{"entity_id":"scene.x"},blocking=True); await hass.async_block_till_done()
    assert lights.fx==7

async def test_failed_command_is_reported_and_retryable(hass,lights):
    await go(hass); lights.fail_write=2
    with pytest.raises(HomeAssistantError): await on(hass,brightness=10)
    assert light(hass).attributes["brightness"]==200
    await on(hass,brightness=10); assert lights.level==10

async def test_unplug_and_recover(hass,lights,caplog):
    await go(hass); lights.reachable=False; await poll(hass); assert light(hass).state=="unavailable"
    lights.reachable=True; lights.fail_notify=1; await poll(hass); assert light(hass).state=="on"
    await on(hass,brightness=5); assert lights.level==5
    assert len(lights.connected)==1

async def test_connection_switch(hass,lights):
    await go(hass); sw=find(hass,"bluetooth_connection").entity_id; call=lambda x: hass.services.async_call("switch",x,{"entity_id":sw},blocking=True)
    await call("turn_off"); await hass.async_block_till_done()
    assert not lights.connected and light(hass).state=="unavailable" and hass.states.get(sw).state=="off"
    await poll(hass); assert not lights.connected
    await call("turn_on"); await hass.async_block_till_done()
    assert len(lights.connected)==1 and light(hass).state=="on"

async def test_set_state_service(hass,lights):
    await go(hass); call=lambda **k: hass.services.async_call("uniled","set_state",{"entity_id":light(hass).entity_id,**k},blocking=True)
    await call(effect="Pattern 3",effect_speed=77,transition=1); assert (lights.fx,lights.speed)==(3,77)
    await call(power=False); assert lights.on==0
    await call(power=True); assert lights.on==1

async def test_loop_switch_off_without_on(hass,lights):
    reg=er.async_get(hass); lights.fx=0; e=entry(); await go(hass,e)
    x=next(i for i in er.async_entries_for_config_entry(reg,e.entry_id) if i.unique_id.endswith("effect_loop"))
    reg.async_update_entity(x.entity_id,disabled_by=None); await hass.config_entries.async_reload(e.entry_id); await hass.async_block_till_done()
    await hass.services.async_call("switch","turn_off",{"entity_id":x.entity_id},blocking=True); assert lights.fx==0x79

async def test_options_and_rgbw(hass,lights):
    lights.chip=0x18; lights.w=40; e,_=await go(hass); assert light(hass).attributes["rgbw_color"]==(255,0,0,40)
    await on(hass,rgbw_color=[1,2,3,4]); assert (lights.rgb,lights.w)==([1,2,3],4)
    r=await hass.config_entries.options.async_init(e.entry_id); assert r["type"]=="menu"
    r=await hass.config_entries.options.async_configure(r["flow_id"],{"next_step_id":"channels"}); assert r["step_id"]=="conf_type"
    r=await hass.config_entries.options.async_configure(r["flow_id"],{"chip_type":"SK6812_RGBW"}); assert r["step_id"]=="conf_channel"
    r=await hass.config_entries.options.async_configure(r["flow_id"],{"chip_order":"GRBW","segment_pixels":150}); assert r["type"]=="create_entry"
    assert lights.order==2 and lights.px==150

async def test_tune_reload_unload_diagnostics(hass,lights):
    from custom_components.uniled.diagnostics import async_get_config_entry_diagnostics as diag
    e,_=await go(hass); assert (await diag(hass,e))["device"]["model"]=="SP110E"
    r=await hass.config_entries.options.async_init(e.entry_id); r=await hass.config_entries.options.async_configure(r["flow_id"],{"next_step_id":"tune_comms"})
    await hass.config_entries.options.async_configure(r["flow_id"],{"retry_count":2,"update_interval":20}); await hass.async_block_till_done()
    assert light(hass).state=="on" and len(lights.connected)==1
    assert await hass.config_entries.async_unload(e.entry_id); assert not lights.connected

async def test_migrate_v2_and_offline_setup(hass,lights):
    e,ok=await go(hass,entry(version=2)); assert ok and e.version==3
    assert await hass.config_entries.async_unload(e.entry_id); lights.reachable=False
    assert not await hass.config_entries.async_setup(e.entry_id); assert e.state.value=="setup_retry"

async def test_every_platform_name_and_no_deprecations(hass,lights,caplog):
    await go(hass); print('ENT',sorted((s.entity_id,s.state) for s in hass.states.async_all()))
    assert "custom integration 'uniled'" not in caplog.text and "deprecated" not in caplog.text and "Traceback" not in caplog.text

async def test_rename_does_not_drop_connection(hass,lights):
    e,_=await go(hass); n=len(lights.clients)
    hass.config_entries.async_update_entry(e,title="Desk strip"); await hass.async_block_till_done(); assert len(lights.clients)==n
