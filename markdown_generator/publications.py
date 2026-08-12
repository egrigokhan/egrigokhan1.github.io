
# coding: utf-8

# # Publications markdown generator for academicpages
# 
# Takes a TSV of publications with metadata and converts them for use with [academicpages.github.io](academicpages.github.io). This is an interactive Jupyter notebook, with the core python code in publications.py. Run either from the `markdown_generator` folder after replacing `publications.tsv` with one that fits your format.
# 
# TODO: Make this work with BibTex and other databases of citations, rather than Stuart's non-standard TSV format and citation style.
# 

# ## Data format
# 
# The TSV needs to have the following columns: pub_date, title, venue, excerpt, citation, site_url, and paper_url, with a header at the top. 
# 
# - `excerpt` and `paper_url` can be blank, but the others must have values. 
# - `pub_date` must be formatted as YYYY-MM-DD.
# - `url_slug` will be the descriptive part of the .md file and the permalink URL for the page about the paper. The .md file will be `YYYY-MM-DD-[url_slug].md` and the permalink will be `https://[yourdomain]/publications/YYYY-MM-DD-[url_slug]`


# ## Import pandas
# 
# We are using the very handy pandas library for dataframes.

# In[2]:

import os


# ## Import TSV
# 
# Pandas makes this easy with the read_csv function. We are using a TSV, so we specify the separator as a tab, or `\t`.
# 
# I found it important to put this data in a tab-separated values format, because there are a lot of commas in this kind of data and comma-separated values can get messed up. However, you can modify the import statement, as pandas also has read_excel(), read_json(), and others.


# ## Escape special characters
# 
# YAML is very picky about how it takes a valid string, so we are replacing single and double quotes (and ampersands) with their HTML encoded equivilents. This makes them look not so readable in raw format, but they are parsed and rendered nicely.

# In[4]:

html_escape_table = {
    "&": "&amp;",
    '"': "&quot;",
    "'": "&apos;"
    }

def html_escape(text):
    """Produce entities within text."""
    return "".join(html_escape_table.get(c,c) for c in text)


# ## Creating the markdown files
# 
# This is where the heavy lifting is done. This loops through all the rows in the TSV dataframe, then starts to concatentate a big string (```md```) that contains the markdown for each type. It does the YAML metadata first, then does the description for the individual page. If you don't want something to appear (like the "Recommended citation")

# In[5]:

def generate_publication_md(pub_date, url_slug, title, venue, citation,
                             excerpt="", paper_url=""):
    """Build the markdown filename and content for a single publication row.

    Mirrors the original inline loop body exactly. ``excerpt`` and
    ``paper_url`` may be blank; the others must have values. ``title`` and the
    recommended-citation line are *not* escaped (matching the original), while
    ``venue``, ``citation`` and ``excerpt`` are HTML-escaped for YAML/HTML
    safety. Returns ``(md_filename, md)``.
    """
    md_filename = str(pub_date) + "-" + url_slug + ".md"
    html_filename = str(pub_date) + "-" + url_slug

    ## YAML variables

    md = "---\ntitle: \""   + title + '"\n'

    md += """collection: publications"""

    md += """\npermalink: /publication/""" + html_filename

    if len(str(excerpt)) > 5:
        md += "\nexcerpt: '" + html_escape(excerpt) + "'"

    md += "\ndate: " + str(pub_date) 

    md += "\nvenue: '" + html_escape(venue) + "'"

    if len(str(paper_url)) > 5:
        md += "\npaperurl: '" + paper_url + "'"

    md += "\ncitation: '" + html_escape(citation) + "'"

    md += "\n---"

    ## Markdown description for individual page

    if len(str(paper_url)) > 5:
        md += "\n\n<a href='" + paper_url + "'>Download paper here</a>\n" 

    if len(str(excerpt)) > 5:
        md += "\n" + html_escape(excerpt) + "\n"

    md += "\nRecommended citation: " + citation

    md_filename = os.path.basename(md_filename)

    return md_filename, md


def main():
    import pandas as pd

    publications = pd.read_csv("publications.tsv", sep="\t", header=0)

    for row, item in publications.iterrows():
        md_filename, md = generate_publication_md(
            item.pub_date, item.url_slug, item.title, item.venue,
            item.citation, item.excerpt, item.paper_url)

        with open("../_publications/" + md_filename, 'w') as f:
            f.write(md)


if __name__ == "__main__":
    main()
