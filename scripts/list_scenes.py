"""Keşif: bir bölgenin seçilen tarih aralığındaki az bulutlu Sentinel-2 görüntülerini listeler.

    python scripts/list_scenes.py
    python scripts/list_scenes.py --bbox 28.0 36.7 28.5 37.0 --start 2021-05-01 --end 2021-10-31 --cloud 15
"""
import argparse
from wildfire.config import BBOX_4326, EVENT
from wildfire.imagery import get_catalog


def main():
    ap = argparse.ArgumentParser(description="Az bulutlu Sentinel-2 sahnelerini listeler.")
    ap.add_argument("--bbox", nargs=4, type=float, default=BBOX_4326,
                    metavar=("MINLON", "MINLAT", "MAXLON", "MAXLAT"))
    ap.add_argument("--start", default=f"{EVENT.fire_year}-05-01")
    ap.add_argument("--end", default=f"{EVENT.fire_year}-10-31")
    ap.add_argument("--cloud", type=float, default=15.0)
    args = ap.parse_args()

    catalog = get_catalog()
    search = catalog.search(
        collections=["sentinel-2-l2a"],
        bbox=args.bbox,
        datetime=f"{args.start}/{args.end}",
        query={"eo:cloud_cover": {"lt": args.cloud}},
    )

    items = sorted(search.items(), key=lambda it: it.datetime)

    print(f"Bbox: {args.bbox} | Tarih: {args.start} - {args.end} | Bulut < %{args.cloud:g}")
    print(f"Toplam {len(items)} görüntü:\n")
    for item in items:
        cc = item.properties["eo:cloud_cover"]
        print(f"{item.datetime.date()}  bulutluluk: %{cc:.2f}  id: {item.id}")


if __name__ == "__main__":
    main()