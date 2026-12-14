""" Manitoba の地図提供元定義。"""
from .canada import REGION

SOURCES = {'manitoba_contours': {'name': 'Manitoba Waterbody Contours',
                       'url': 'https://tiles.arcgis.com/tiles/mMUesHYPkXjaFGfS/arcgis/rest/services/Manitoba_Waterbody_Contours_VectorTile/VectorTileServer/tile/{z}/{y}/{x}.pbf',
                       'extension': 'png',
                       'attribution': 'Contains information from the Government of Manitoba, licensed under '
                                      'the OpenMB Information and Data Use License (Manitoba.ca/OpenMB)',
                       'information_url': 'https://open.canada.ca/data/en/dataset/2ad8ae90-3476-be20-0df0-ff2b540deeed',
                       'notice_name': 'CA: Manitoba / Waterbody contours',
                       'tile_bounds': [49, -102, 60, -88],
                       'preview_route': 'manitoba-contours',
                       'notices': ['OpenMB: '
                                   'https://www.gov.mb.ca/asset_library/en/legal/OpenMB-Information-Data-Use-Licence.pdf',
                                   'Manitoba depth contours: rasterized from published vector tiles; '
                                   'surveyed lakes only. No contours does not mean zero depth. Do not use '
                                   'for navigation.'],
                       'preview': [{'url': '/manitoba-contours/{z}/{x}/{y}.png',
                                    'options': {'minZoom': 11,
                                                'maxZoom': 18,
                                                'maxNativeZoom': 17,
                                                'noWrap': True,
                                                'bounds': [[49, -102], [60, -88]],
                                                'attribution': 'Contains information from the Government of '
                                                               'Manitoba, licensed under the OpenMB '
                                                               'Information and Data Use License '
                                                               '(Manitoba.ca/OpenMB)'}}]}}


def render_contours(data):
    from manitoba_contours import render
    try:
        return render(data)
    except (IndexError, StopIteration, KeyError, ValueError, OSError, RuntimeError) as exc:
        raise ValueError("Invalid Manitoba vector tile") from exc

SOURCES["manitoba_contours"]["renderer"] = render_contours
