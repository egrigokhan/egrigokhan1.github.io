# # Leaflet cluster map of talk locations
#
# (c) 2016-2017 R. Stuart Geiger, released under the MIT license
#
# Run this from the _talks/ directory, which contains .md files of all your talks. 
# This scrapes the location YAML field from each .md file, geolocates it with
# geopy/Nominatim, and uses the getorg library to output data, HTML,
# and Javascript for a standalone cluster map.
#
# Requires: glob, getorg, geopy

import glob


def parse_location(text):
    """Extract the location string from a markdown file's YAML front matter.

    Searches for the pattern ``location: "..."`` anywhere in *text* and
    returns the value between the double quotes.  Returns ``None`` when the
    pattern is not found, so callers can decide whether to keep a previous
    value or reset -- matching the original script behaviour where the
    ``location`` variable retains its previous value across files that lack
    a location field.

    .. note::

       The original code uses ``> 1`` rather than ``>= 0`` for the
       ``str.find`` check, so a ``location: "`` prefix at character offset
       0 or 1 is silently skipped.  This quirk is preserved for
       byte-identical behaviour.
    """
    if text.find('location: "') > 1:
        loc_start = text.find('location: "') + 11
        lines_trim = text[loc_start:]
        loc_end = lines_trim.find('"')
        return lines_trim[:loc_end]
    return None


def main():
    import getorg
    from geopy import Nominatim

    g = glob.glob("*.md")

    geocoder = Nominatim()
    location_dict = {}
    location = ""
    permalink = ""
    title = ""

    for file in g:
        with open(file, 'r') as f:
            lines = f.read()
            parsed = parse_location(lines)
            if parsed is not None:
                location = parsed

            location_dict[location] = geocoder.geocode(location)
            print(location, "\n", location_dict[location])

    m = getorg.orgmap.create_map_obj()
    getorg.orgmap.output_html_cluster_map(location_dict, folder_name="../talkmap", hashed_usernames=False)


if __name__ == "__main__":
    main()
