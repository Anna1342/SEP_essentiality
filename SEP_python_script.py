'''
We already downloaded all standard technical specification (TS) documents via the etsi_documents.py script that will create a folder with all the standard texts.
We need to parse the column 'relevant_standard_documents' on the data_sep_anna.csv file to get only the info that we need and match with the pdf files in the folder
'''
# Import necessary libraries 
import pandas as pd
import re
import os
import shutil

#Step 1 :  Charge the CSV file
SEP_dataset = pd.read_csv("data_sep_anna.csv", sep=",", encoding="utf-8")
print(SEP_dataset.columns)

print(SEP_dataset["relevant_standard_documents"].apply(type).value_counts())

#Step 2 : Create a function that is cleaning and uniformization/normalization of the column to extract only the identifiers numbers of the standards (without versions)
copy_SEP_dataset = SEP_dataset.copy() # we use a copy to nit modify the original dataset

def extract_standard_codes(text): # extract codes like "TS26401" without versions, parentheses, points, spaces
    if pd.isna(text):
        return []
    # the pattern variable helps locate standard codes directly with their complete form, and then just cleans up the spaces and full stops to get a standard format
    pattern = r'\b((?:TS|TR)\s*\d{2,3}[ .]?\d{2,3})(?:\s*\(.*?\)|\s*v\d+(?:\.\d+)*|\s*)?\b'
    matches = re.findall(pattern, text, flags=re.IGNORECASE) # used to find all the occurrences of the pattern we jusst created in our column (can also be used later for our pdf files)
    standard_numbers = []
    for match in matches:
        cleaned = re.sub(r'[ .]', '', match.upper()) # remove spaces and points of the final number to make it uniform
        standard_numbers.append(cleaned)
    
    return list(set(standard_numbers))  # delete the duplicates 


# Step 3 : Apply to the column 'relevant_standard_documents' to extract the standard codes and create a new column with cleaned identifiers
copy_SEP_dataset["new_relevant_standard_documents"] = copy_SEP_dataset["relevant_standard_documents"].apply(extract_standard_codes)
print(copy_SEP_dataset["new_relevant_standard_documents"])
copy_SEP_dataset.to_csv("data_sep_anna_cleaned.csv", index=False)

# Step 4 : Count the number of unique standard to match with the pdf files
# First we take all the unique codes that appears in the 'new_relevant_standard_documents' 
all_codes = set()
for codes_list in df["new_relevant_standard_documents"]:
    if isinstance(codes_list, list):
        all_codes.update([code.upper() for code in codes_list])

print(f"Total unique standard codes to match: {len(all_codes)}")
print(all_codes)