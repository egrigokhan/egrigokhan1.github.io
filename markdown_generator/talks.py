
# coding: utf-8

# # Talks markdown generator for academicpages
# 
# Takes a TSV of talks with metadata and converts them for use with [academicpages.github.io](academicpages.github.io). This is an interactive Jupyter notebook ([see more info here](http://jupyter-notebook-beginner-guide.readthedocs.io/en/latest/what_is_jupyter.html)). The core python code is also in `talks.py`. Run either from the `markdown_generator` folder after replacing `talks.tsv` with one containing your data.
# 
# TODO: Make this work with BibTex and other databases, rather than Stuart's non-standard TSV format and citation style.

# In[1]:

import os


# ## Data format
# 
# The TSV needs to have the following columns: title, type, url_slug, venue, date, location, talk_url, description, with a header at the top. Many of these fields can be blank, but the columns must be in the TSV. 
# 
# - Fields that cannot be blank: `title`, `url_slug`, `date`. All else can be blank. `type` defaults to "Talk" 
# - `date` must be formatted as YYYY-MM-DD.
# - `url_slug` will be the descriptive part of the .md file and the permalink URL for the page about the paper. 
#     - The .md file will be `YYYY-MM-DD-[url_slug].md` and the permalink will be `https://[yourdomain]/talks/YYYY-MM-DD-[url_slug]`
#     - The combination of `url_slug` and `date` must be unique, as it will be the basis for your filenames


# ## Import TSV
# 
# Pandas makes this easy with the read_csv function. We are using a TSV, so we specify the separator as a tab, or `\t`.
# 
# I found it important to put this data in a tab-separated values format, because there are a lot of commas in this kind of data and comma-separated values can get messed up. However, you can modify the import statement, as pandas also has read_excel(), read_json(), and others.

# In[3]:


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
    if type(text) is str:
        return "".join(html_escape_table.get(c,c) for c in text)
    else:
        return "False"


# ## Creating the markdown files
# 
# This is where the heavy lifting is done. This loops through all the rows in the TSV dataframe, then starts to concatentate a big string (```md```) that contains the markdown for each type. It does the YAML metadata first, then does the description for the individual page.

# In[5]:

def generate_talk_md(date, url_slug, title, talk_type="", venue="",
                     location="", talk_url="", description=""):
    """Build the markdown filename and content for a single talk row.

    Mirrors the original inline loop body exactly. ``title``, ``url_slug`` and
    ``date`` must have values; the rest may be blank. ``type`` defaults to
    "Talk" when blank/short. Note that -- matching the original -- the YAML
    ``date`` field is only emitted when a ``location`` is present, and
    ``venue``/``location`` are *not* HTML-escaped (only ``description`` is).
    Returns ``(md_filename, md)``.
    """
    md_filename = str(date) + "-" + url_slug + ".md"
    html_filename = str(date) + "-" + url_slug 

    md = "---\ntitle: \""   + title + '"\n'
    md += "collection: talks" + "\n"

    if len(str(talk_type)) > 3:
        md += 'type: "' + talk_type + '"\n'
    else:
        md += 'type: "Talk"\n'

    md += "permalink: /talks/" + html_filename + "\n"

    if len(str(venue)) > 3:
        md += 'venue: "' + venue + '"\n'

    if len(str(location)) > 3:
        md += "date: " + str(date) + "\n"

    if len(str(location)) > 3:
        md += 'location: "' + str(location) + '"\n'

    md += "---\n"

    if len(str(talk_url)) > 3:
        md += "\n[More information here](" + talk_url + ")\n" 

    if len(str(description)) > 3:
        md += "\n" + html_escape(description) + "\n"

    md_filename = os.path.basename(md_filename)

    return md_filename, md


def main():
    import pandas as pd

    talks = pd.read_csv("talks.tsv", sep="\t", header=0)

    for row, item in talks.iterrows():
        md_filename, md = generate_talk_md(
            item.date, item.url_slug, item.title, item.type, item.venue,
            item.location, item.talk_url, item.description)

        with open("../_talks/" + md_filename, 'w') as f:
            f.write(md)


if __name__ == "__main__":
    main()
