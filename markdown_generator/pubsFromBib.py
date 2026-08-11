#!/usr/bin/env python
# coding: utf-8

# # Publications markdown generator for academicpages
# 
# Takes a set of bibtex of publications and converts them for use with [academicpages.github.io](academicpages.github.io). This is an interactive Jupyter notebook ([see more info here](http://jupyter-notebook-beginner-guide.readthedocs.io/en/latest/what_is_jupyter.html)). 
# 
# The core python code is also in `pubsFromBibs.py`. 
# Run either from the `markdown_generator` folder after replacing updating the publist dictionary with:
# * bib file names
# * specific venue keys based on your bib file preferences
# * any specific pre-text for specific files
# * Collection Name (future feature)
# 
# TODO: Make this work with other databases of citations, 
# TODO: Merge this with the existing TSV parsing solution


from time import strptime
import string
import html
import os
import re

#todo: incorporate different collection types rather than a catch all publications, requires other changes to template
publist = {
    "proceeding": {
        "file" : "proceedings.bib",
        "venuekey": "booktitle",
        "venue-pretext": "In the proceedings of ",
        "collection" : {"name":"publications",
                        "permalink":"/publication/"}
        
    },
    "journal":{
        "file": "pubs.bib",
        "venuekey" : "journal",
        "venue-pretext" : "",
        "collection" : {"name":"publications",
                        "permalink":"/publication/"}
    } 
}

html_escape_table = {
    "&": "&amp;",
    '"': "&quot;",
    "'": "&apos;"
    }

def html_escape(text):
    """Produce entities within text."""
    return "".join(html_escape_table.get(c,c) for c in text)


def parse_month(month):
    """Parse a bibtex month value into a zero-padded 2-digit string.

    Mirrors the original inline logic exactly:
    * short numeric values (length < 3) are zero-padded, e.g. "5" -> "05"
    * anything else is parsed as an abbreviated month name ("%b"),
      e.g. "jul" -> "07", "December" -> "12"
    """
    pub_month = "01"
    if(len(month) < 3):
        pub_month = "0"+month
        pub_month = pub_month[-2:]
    elif(month not in range(12)):
        tmnth = strptime(month[:3],'%b').tm_mon   
        pub_month = "{:02d}".format(tmnth) 
    else:
        pub_month = str(month)
    return pub_month


def clean_bib_text(text):
    """Strip bibtex formatting braces and backslashes from a field value."""
    return text.replace("{", "").replace("}","").replace("\\","")


def make_url_slug(title):
    """Convert a bibtex title into a URL-safe slug.

    Removes bibtex formatting, replaces spaces with dashes, strips anything
    in square brackets and any non-alphanumeric characters (except ``_`` and
    ``-``), then collapses runs of dashes.
    """
    clean_title = clean_bib_text(title).replace(" ", "-")    
    url_slug = re.sub("\\[.*\\]|[^a-zA-Z0-9_-]", "", clean_title)
    url_slug = url_slug.replace("--","-")
    return url_slug


def make_filenames(pub_date, url_slug):
    """Build the markdown and html (permalink) filenames for a publication."""
    md_filename = (str(pub_date) + "-" + url_slug + ".md").replace("--","-")
    html_filename = (str(pub_date) + "-" + url_slug).replace("--","-")
    return md_filename, html_filename


def generate_for_entry(bib_id, entry, source_cfg):
    """Build the (md_filename, markdown_content) for a single bibtex entry.

    ``entry`` is a pybtex entry object (as yielded by ``bibdata.entries``) and
    ``source_cfg`` is one of the ``publist`` dictionaries. Raises ``KeyError``
    when a required field (year, title, or the configured venue key) is
    missing, matching the original behaviour.
    """
    b = entry.fields

    pub_year = f'{b["year"]}'
    pub_month = "01"
    pub_day = "01"

    if "month" in b.keys(): 
        pub_month = parse_month(b["month"])
    if "day" in b.keys(): 
        pub_day = str(b["day"])

    pub_date = pub_year+"-"+pub_month+"-"+pub_day

    url_slug = make_url_slug(b["title"])
    md_filename, html_filename = make_filenames(pub_date, url_slug)

    #Build Citation from text
    citation = ""

    #citation authors - todo - add highlighting for primary author?
    for author in entry.persons["author"]:
        citation = citation+" "+author.first_names[0]+" "+author.last_names[0]+", "

    clean_title = clean_bib_text(b["title"]).replace(" ", "-")

    #citation title
    citation = citation + "\"" + html_escape(clean_bib_text(b["title"])) + ".\""

    #add venue logic depending on citation type
    venue = source_cfg["venue-pretext"]+clean_bib_text(b[source_cfg["venuekey"]])

    citation = citation + " " + html_escape(venue)
    citation = citation + ", " + pub_year + "."

    
    ## YAML variables
    md = "---\ntitle: \""   + html_escape(clean_bib_text(b["title"])) + '"\n'
    
    md += """collection: """ +  source_cfg["collection"]["name"]

    md += """\npermalink: """ + source_cfg["collection"]["permalink"]  + html_filename
    
    note = False
    if "note" in b.keys():
        if len(str(b["note"])) > 5:
            md += "\nexcerpt: '" + html_escape(b["note"]) + "'"
            note = True

    md += "\ndate: " + str(pub_date) 

    md += "\nvenue: '" + html_escape(venue) + "'"
    
    url = False
    if "url" in b.keys():
        if len(str(b["url"])) > 5:
            md += "\npaperurl: '" + b["url"] + "'"
            url = True

    md += "\ncitation: '" + html_escape(citation) + "'"

    md += "\n---"

    
    ## Markdown description for individual page
    if note:
        md += "\n" + html_escape(b["note"]) + "\n"

    if url:
        md += "\n[Access paper here](" + b["url"] + "){:target=\"_blank\"}\n" 
    else:
        md += "\nUse [Google Scholar](https://scholar.google.com/scholar?q="+html.escape(clean_title.replace("-","+"))+"){:target=\"_blank\"} for full citation"

    md_filename = os.path.basename(md_filename)

    return md_filename, md


if __name__ == "__main__":
    from pybtex.database.input import bibtex
    import pybtex.database.input.bibtex 

    for pubsource in publist:
        parser = bibtex.Parser()
        bibdata = parser.parse_file(publist[pubsource]["file"])

        #loop through the individual references in a given bibtex file
        for bib_id in bibdata.entries:
            #reset default date
            b = bibdata.entries[bib_id].fields
            try:
                md_filename, md = generate_for_entry(
                    bib_id, bibdata.entries[bib_id], publist[pubsource])

                with open("../_publications/" + md_filename, 'w') as f:
                    f.write(md)
                print(f'SUCESSFULLY PARSED {bib_id}: \"', b["title"][:60],"..."*(len(b['title'])>60),"\"")
            # field may not exist for a reference
            except KeyError as e:
                print(f'WARNING Missing Expected Field {e} from entry {bib_id}: \"', b["title"][:30],"..."*(len(b['title'])>30),"\"")
                continue
