"""Review-only image cues derived from existing source-linked analyses."""
from collections import defaultdict
from contextlib import closing
import json
import sqlite3


def color_cue(colors, minimum=.10, margin=.06):
    if not colors or colors[0]['image_fraction'] < minimum:
        return None
    top = colors[0]
    runner_up = colors[1]['image_fraction'] if len(colors)>1 else 0
    return top['color'] if top['image_fraction']-runner_up >= margin else None


def proposal_cues(evidence, center):
    silhouette = evidence.get('silhouette', {})
    bounds = silhouette.get('foreground_bounds')
    dimensions = evidence.get('dimensions_sample')
    if not bounds or not dimensions:
        return set()
    x1,y1,x2,y2 = bounds
    width,height = dimensions
    # Reject edge-touching and tiny silhouettes before considering regional color.
    if not (x1>0 and y1>0 and x2<width and y2<height and
            (x2-x1)*(y2-y1)>=.15*width*height):
        return set()
    cues = set()
    color = color_cue(evidence.get('packaging_colors', ()))
    if color and color == color_cue(center):
        cues.add(('packaging',color))
    # Top-of-image colors are ambiguous on boxes and tubes. Keep cap, OCR
    # and multi-type silhouette hypotheses in employee review.
    label = color_cue(evidence.get('label_region_colors', ()),minimum=.15)
    if label and label == color and color == color_cue(center):
        cues.add(('label',label))
    return cues


def read_proposals(photos, store):
    result = {}
    if not photos:
        return result
    with closing(sqlite3.connect(store.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        sources = {}
        for sku,digest,source in db.execute("""SELECT sku,digest,source_hash FROM photos
                 WHERE verification='verified' ORDER BY verified_at DESC,rowid DESC"""):
            if photos.get(sku)==digest:
                sources.setdefault(sku,source)
        analyses = defaultdict(dict)
        for source,method,evidence in db.execute("""SELECT source_hash,method,evidence FROM analyses
                 WHERE verification='proposed' AND method IN
                 ('phase11-regions-v2','phase12-regions-v1','center-hsv-v1')"""):
            analyses[source][method] = json.loads(evidence)
        for sku,source in sources.items():
            entries = analyses[source]
            cues = proposal_cues(entries.get('phase12-regions-v1') or entries.get('phase11-regions-v2',{}),
                                 entries.get('center-hsv-v1',()))
            if cues:
                result[sku] = frozenset(cues)
    return result
