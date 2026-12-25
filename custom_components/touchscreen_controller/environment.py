"""Cached forecasts and US coastal tide predictions, outside control dispatch."""
import asyncio
from datetime import datetime, timedelta, timezone
import math
import re
from zoneinfo import ZoneInfo
from .modules import finite

CONDITIONS={'clear-night':'Clear night','cloudy':'Cloudy','exceptional':'Exceptional conditions','fog':'Fog','hail':'Hail','lightning':'Thunderstorms','lightning-rainy':'Thunderstorms with rain','partlycloudy':'Partly cloudy','pouring':'Heavy rain','rainy':'Rain','snowy':'Snow','snowy-rainy':'Rain and snow','sunny':'Sunny','windy':'Windy','windy-variant':'Windy and cloudy'}
def condition(value):return CONDITIONS.get(value,str(value or '').replace('_',' ').replace('-',' ').capitalize())
def weather_icon(value):
 return 'weather_sun' if value=='sunny' else 'weather_moon' if value=='clear-night' else 'weather_rain' if value in ('rainy','pouring','lightning-rainy') else 'weather_snow' if value in ('snowy','snowy-rainy','hail') else 'weather_cloud' if value in ('cloudy','fog','windy-variant') else 'cloud-sun'
def forecast_rows(rows,zone='UTC',kind='daily',now=None):
 now=now or datetime.now(timezone.utc);local=ZoneInfo(zone);valid=[]
 for row in rows if isinstance(rows,list) else []:
  if not isinstance(row,dict):continue
  try:stamp=datetime.fromisoformat(row['datetime'])
  except (KeyError,TypeError,ValueError):continue
  if stamp.tzinfo is None:continue
  if kind=='hourly' and stamp<now-timedelta(hours=1):continue
  if kind!='hourly' and stamp.astimezone(local).date()<now.astimezone(local).date():continue
  valid.append((stamp.astimezone(local),row))
 valid.sort(key=lambda p:p[0]);out=[]
 if kind=='hourly':
  days={}
  for stamp,row in valid:
   temp=finite(row.get('temperature'))
   if temp is None:continue
   day=days.setdefault(stamp.date(),[]);day.append((stamp,row,temp))
  for date,values in list(days.items())[:5]:
   warmest=max(values,key=lambda p:p[2]);conditions=[p for p in values if 10<=p[0].hour<=18] or values;representative=max(conditions,key=lambda p:p[2])[1];rain=[finite(p[1].get('precipitation_probability')) for p in values];rain=[v for v in rain if v is not None]
   out.append({'label':date.strftime('%a'),'condition':condition(representative.get('condition')),'icon':weather_icon(representative.get('condition')),'high':warmest[2],'low':min(p[2] for p in values),'rain':max(rain) if rain else None})
  return out
 for stamp,row in valid[:5]:
  out.append({'label':stamp.strftime('%a'),'condition':condition(row.get('condition')),'icon':weather_icon(row.get('condition')),'high':finite(row.get('temperature')),'low':finite(row.get('templow')),'rain':finite(row.get('precipitation_probability'))})
 return out

def nearest_stations(lat,lon,stations):
 def distance(s):
  a,b=math.radians(lat),math.radians(float(s['lat']));dl=math.radians(float(s['lng'])-lon)
  return 6371*2*math.asin(min(1,math.sqrt(math.sin((b-a)/2)**2+math.cos(a)*math.cos(b)*math.sin(dl/2)**2)))
 result=[]
 for s in stations:
  try:
   if s.get('type','R')=='R' and re.fullmatch(r'\d{7}',str(s['id'])):result.append({'id':s['id'],'name':str(s['name'])[:80],'distance_km':round(distance(s))})
  except (KeyError,TypeError,ValueError):continue
 return sorted(result,key=lambda s:s['distance_km'])[:5]

async def get_json(hass,url,params=None):
 from homeassistant.helpers.aiohttp_client import async_get_clientsession
 async with asyncio.timeout(20):
  async with async_get_clientsession(hass).get(url,params=params) as response:
   response.raise_for_status();return await response.json()

async def lookup_tides(hass,zipcode):
 if not isinstance(zipcode,str) or not re.fullmatch(r'\d{5}',zipcode):raise ValueError('Enter a five-digit US ZIP code')
 place=await get_json(hass,'https://api.zippopotam.us/us/'+zipcode)
 locations=place.get('places',[])
 if not locations:raise ValueError('ZIP code not found')
 store=hass.data.setdefault('touchscreen_controller',{})
 stations=store.get('tide_station_catalog')
 if stations is None:
  data=await get_json(hass,'https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json',{'type':'tidepredictions'})
  stations=data.get('stations',[]);store['tide_station_catalog']=stations
 p=locations[0];choices=nearest_stations(float(p['latitude']),float(p['longitude']),stations)
 if not choices:raise ValueError('No NOAA prediction stations found')
 return {'zip':zipcode,'place':p['place name']+', '+p['state abbreviation'],'stations':choices,'inland':choices[0]['distance_km']>100}

def tide_series(data,station,now=None):
 now=now or datetime.now(timezone.utc);points=[]
 for row in data.get('predictions',[]):
  try:
   stamp=datetime.strptime(row['t'],'%Y-%m-%d %H:%M').replace(tzinfo=timezone.utc);value=float(row['v'])
   if math.isfinite(value):points.append((stamp,value))
  except (KeyError,ValueError,TypeError):continue
 if len(points)<3:raise ValueError('Station has no continuous tide predictions; choose another station')
 highs=[p for i,p in enumerate(points[1:-1],1) if p[0]>now and p[1]>=points[i-1][1] and p[1]>points[i+1][1]]
 lows=[p for i,p in enumerate(points[1:-1],1) if p[0]>now and p[1]<=points[i-1][1] and p[1]<points[i+1][1]]
 zone=ZoneInfo(station.get('zone','UTC'))
 events=sorted([('High',p) for p in highs]+[('Low',p) for p in lows],key=lambda e:e[1][0])[:2]
 upcoming=' · '.join(kind+' '+p[0].astimezone(zone).strftime('%H:%M' if station.get('h24') else '%-I:%M %p') for kind,p in events)
 return {'available':True,'state':'predicted','value':upcoming or 'Tide predictions','station':station['name'],'unit':'ft MLLW','curve':[round(v,2) for _,v in points[:49]],'start_epoch':int(points[0][0].timestamp()),'end_epoch':int(points[min(48,len(points)-1)][0].timestamp()),'now_epoch':int(now.timestamp()),'start':points[0][0].astimezone(zone).strftime('%-I%p'),'end':points[min(48,len(points)-1)][0].astimezone(zone).strftime('%-I%p'),'commands':[],'stale':False,'source':'NOAA predictions'}

def tide_24h(config):
 from .design import clock_24h,design_from_config
 return clock_24h(design_from_config(config),config.get('_country'))

async def refresh_environment(hass,config):
 cache=config.setdefault('_environment',{})
 from .music_library import refresh_favorites
 entities=set(config.get('module_bindings',{}).values()) | {e for targets in config.get('control_bindings',{}).values() for e in targets.values()}
 for entity in sorted(e for e in entities if e.startswith('media_player.')):
  await refresh_favorites(hass,entity,config.setdefault('_music_library',{}))
 weather=set(v for v in config.get('module_bindings',{}).values() if v.startswith('weather.')) | set(v for targets in config.get('control_bindings',{}).values() for v in targets.values() if v.startswith('weather.'))
 for entity in weather:
  state=hass.states.get(entity);features=state.attributes.get('supported_features',0) if state else 0
  kind='daily' if features&1 else 'hourly' if features&2 else 'twice_daily' if features&4 else None
  if not kind:cache[entity]={'forecast':[],'forecast_note':'This weather provider has no forecast'};continue
  try:
   async with asyncio.timeout(20):result=await hass.services.async_call('weather','get_forecasts',{'entity_id':entity,'type':kind},blocking=True,return_response=True)
   cache[entity]={'forecast':forecast_rows((result or {}).get(entity,{}).get('forecast',[]),config.get('time_zone','UTC'),kind),'forecast_type':'hourly_range' if kind=='hourly' else kind,'forecast_note':'Ranges from available hourly forecasts' if kind=='hourly' else ''}
  except Exception:cache[entity]={**cache.get(entity,{}),'forecast_note':'Forecast temporarily unavailable','forecast_stale':True}
 for mid,station in config.get('tide_locations',{}).items():
  try:
   now=datetime.now(timezone.utc).replace(minute=0,second=0,microsecond=0)
   data=await get_json(hass,'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter',{'product':'predictions','application':'AlcoveDisplay','begin_date':now.strftime('%Y%m%d %H:%M'),'range':24,'datum':'MLLW','station':station['id'],'time_zone':'gmt','units':'english','interval':'30','format':'json'})
   cache[mid]=tide_series(data,dict(station,zone=config.get('time_zone','UTC'),h24=tide_24h(config)))
  except Exception:cache[mid]={**cache.get(mid,{'available':False,'value':'Tide predictions unavailable','curve':[],'commands':[]}), 'stale':True}
