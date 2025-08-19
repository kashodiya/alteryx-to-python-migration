from pathlib import Path
import numpy as np
import pandas as pd
import requests
import sqlite3

# Node 1: TextInput
# Text Input Data
data_1 = [['https://api.github.com/users/octocat'], ['https://api.github.com/users/defunkt'], ['https://api.github.com/users/pjhyett']]
df_1 = pd.DataFrame(data_1, columns=['URL'])

# Node 2: Download
# Download from URLs
def download_content(url):
    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        return response.text
    except Exception as e:
        print(f'Error downloading {url}: {e}')
        return None

df_2 = df_1.copy()
df_2['DownloadData'] = df_2['URL'].apply(download_content)

# Node 3: DbFileOutput
# File Output
df_2.to_csv('output_data.csv', index=False)
