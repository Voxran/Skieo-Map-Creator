"""Self-check of the entries this app writes into the game's map list (engine/levelentry.py, install.apply_entry) against
the list of the player's own game: a game update that changes its fields fails here. Only reads the game. The second part is
skipped without it. usage: python tests/test_map_list.py"""
import struct
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from skieo_creator import builder, install, paths, system  # noqa: E402
from skieo_creator.engine import legacy_header as lh, levelentry as le  # noqa: E402

# every kind of field reads back as it was written, also the ones no entry of the game's uses yet
SAMPLE = dict(text=b'\0\0\0\0\xff\x01\0\0\0' + install.fstr('Name'), soft=bytes(16) + install.fstr(''), str=install.fstr('/Game/X'),
              obj=b'\xfe\xff\xff\xff', int=b'\x07\0\0\0', double=struct.pack('<d', 0.25), byte=b'\x02', bool=b'\x01',
              names=struct.pack('<i', 2) + bytes(16))
full = {f: SAMPLE[k] for f, k in le.FIELDS}
for d in (full, {k: v for i, (k, v) in enumerate(full.items()) if i % 3}, {'DisplayName': SAMPLE['text']}):
    b = le.encode(d)
    assert le.slices(b + b'after', 0)[1:] == (d, len(b)), d.keys()
try:
    le.slices(struct.pack('<HI', 27 << 9 | 0x180, 0) + bytes(200), 0)      # the game before CL10564
    raise AssertionError('read a list of another layout')
except le.LayoutError as e:
    assert '27 fields' in str(e), e

found = install.find_game()
if not found[0]:
    print('ok (no game: its map list not checked)')
    sys.exit()
with tempfile.TemporaryDirectory(dir=system.work_root(found[0]), prefix='.skimap_') as tmp:
    paks = Path(found[0]) / 'SkiResortSimulator' / 'Content' / 'Paks'
    ua, ue, _ = install.extract_registry(paks, Path(tmp))
stock = install.all_entries(ue)
assert ue[stock[-1][2]:] == bytes(4) and len(stock) > 60, 'the entries end where the list does'
assert all(le.encode(e) == ue[a:b] for a, e, b in stock), 'every entry is written back as it was'
listed = [(True, 'SwissAlps', 46.0, 7.7), (False, 'Northeast', 44.2, -72.9)]
for k, (ice, biome, lat, lon) in enumerate(listed):
    stats = dict(Latitude=lat, Longitude=lon, PeakElevationFeet=9000)
    spec = builder.entry_spec(builder.Names('testmap%d_00000' % k), 'Test Map %d' % k, biome, stats, start_save=ice, ice=ice)
    ua, ue = install.apply_entry(ua, ue, install.custom_entry(spec))
after = install.all_entries(ue)
names = lh.parse(ua)[1]
assert len(after) == len(stock) + 2 and [e for _, e, _ in stock] == [e for _, e, _ in after if b'Test Map' not in e['DisplayName']]
for k, (ice, biome, lat, lon) in enumerate(listed):
    e = next(e for _, e, _ in after if b'Test Map %d' % k in e['DisplayName'])
    assert names[struct.unpack_from('<i', e['Map'], 8)[0]] == builder.Names('testmap%d_00000' % k).mapn
    assert e.get('bHasGlaciers') == (b'\x01' if ice else None) and ('InitialSave' in e) == ice
    assert not {'DioramaMapPath', 'DioramaObstacles', 'DioramaShrinkFactor', 'bDioramaHasGlaciers', 'bIsTutorialMap'} & set(e)
    near = {'SwissAlps': b'Map_zermatt\0', 'Northeast': b'Map_mad_river_glen_real\0'}[biome]
    assert e.get('Difficulty', b'\0') == next(s.get('Difficulty', b'\0') for _, s, _ in stock if near in s['DisplayName'])
print('ok (%d maps in the game\'s list)' % len(stock))
