"""Self-check of a map's terrain material package, made from the player's own game (gamedata.GameData, then
builder.terrain_material): the game's compiled instance as it is, with this Map Creator's settings and nothing else. In
particular no shader code: 1.13.1 put copies of the shaders in, and the game crashed on them once an update had changed
the data it gives its shaders (CL10564). Reads the game into a temporary folder. Skipped without the game.
usage: python tests/test_map_material.py"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from skieo_creator import builder, gamedata, install, paths  # noqa: E402
from skieo_creator.engine import material_params as mp, terrain_material as tm  # noqa: E402

found = install.find_game()
if not found or not found[0]:
    print('map material: skipped (Ski-E-O not found)')
    sys.exit(0)

with tempfile.TemporaryDirectory() as t:
    paths.GAMEDATA = Path(t)
    gd = gamedata.GameData(found[0])
    gd.prepare()
    assert gamedata.GameData(found[0]).ready(), 'read once, not again at the next start'
    files = gd.files()
assert gd.material() == builder.material_signature(files)

ua, ue = builder.terrain_material(files, builder.Names('test0000000000'))
assert [e['cls'] for e in mp._exports(ua)[3]] == ['LandscapeMaterialInstanceConstant']
game = tm.extract(files['stock_umap'], files['stock_uexp'], '/Game/Test')[1]
assert ue.endswith(game[64:]), 'the game\'s own shader maps, unchanged'
assert len(ue) - len(game) < 100, 'something else than the settings was added: %d bytes' % (len(ue) - len(game))
print('map material: all checks passed')
