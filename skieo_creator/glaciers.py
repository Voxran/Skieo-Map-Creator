"""The real glaciers of a map square (OpenStreetMap natural=glacier), as the ice mask the game's own maps carry."""
import numpy as np
from PIL import Image, ImageDraw

from . import geo, resort

N = 1024                                       # the game's own masks: N x N bytes over the landscape, row 0 = north
FINE = 2                                       # drawn this much finer: the soft edge theirs have
QUERY = """[out:json][timeout:25];
(
  way["natural"="glacier"]({s},{w},{n},{e});
  relation["natural"="glacier"]({s},{w},{n},{e});
);
out body;
>;
out skel qt;"""


def fetch(lat, lon, size_m, cancel, progress):
    """raw Overpass JSON (bytes) of the glaciers in the map square; ResortError when no server answers"""
    return resort.fetch(lat, lon, size_m, cancel, progress, query=QUERY, what='glaciers', tag='ice_', timeout=40)


def mask(osm, lat, lon, size_m):
    """N x N uint8, 255 on the ice, or None without any (rock glaciers are rubble: not ice)"""
    nodes, ways, rels = resort.read(osm)
    grid = geo.LocalGrid(lat, lon)
    n, k = N * FINE, N * FINE / size_m
    out = np.zeros((n, n), np.uint8)

    def add(outer, inner=()):
        img = Image.new('L', (n, n))
        for rings, v in ((outer, 255), (inner, 0)):
            for ring in rings:
                P = [nodes[i] for i in ring if i in nodes]
                if len(P) > 3:
                    x, y = grid.to_xy(np.array([p[0] for p in P]), np.array([p[1] for p in P]))
                    ImageDraw.Draw(img).polygon(list(zip((x * k + n / 2).tolist(), (n / 2 - y * k).tolist())), fill=v)
        np.maximum(out, np.asarray(img), out=out)

    def ice(tags):
        return tags.get('natural') == 'glacier' and tags.get('glacier:type') != 'rock'

    for r in rels:                             # each on its own: a hole in one may hold another
        if ice(r.get('tags', {})):
            by = {'inner': [], 'outer': []}
            for m in r.get('members', ()):
                if m.get('type') == 'way':
                    by['inner' if m.get('role') == 'inner' else 'outer'].append(m['ref'])
            add(resort._rings(by['outer'], ways), resort._rings(by['inner'], ways))
    add([ids for ids, tags in ways.values() if ice(tags)])
    m = out.reshape(N, FINE, N, FINE).mean((1, 3)).round().astype(np.uint8)
    return m if (m > 127).any() else None


def on_ice(m, u, v):
    """is the point at the shares u (from the west edge) and v (from the north edge) of the map on ice"""
    return m[tuple(np.clip((np.asarray(t) * N).astype(int), 0, N - 1) for t in (v, u))] > 127


def share(m):
    """the share of the map under ice"""
    return float((m > 127).mean())
