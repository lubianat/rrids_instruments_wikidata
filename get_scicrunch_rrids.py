import requests
import json
import time
from login import API_KEY

# Define your API key and the base URL for the SciCrunch API
API_KEY = "<<YOUR API KEY>>"  # Replace with your API key
BASE_URL = "https://api.scicrunch.io/elastic/v1"
INDEX = "RIN_Tool_pr"  # You can change this to the appropriate index

# Initialize the headers with the API key
headers = {"Content-Type": "application/json", "apikey": API_KEY}


# Function to initiate the scroll request
def start_scroll(query):
    url = f"{BASE_URL}/{INDEX}/_search?scroll=1s"
    response = requests.post(url, headers=headers, data=json.dumps(query))
    if response.status_code == 200:
        return response.json()
    else:
        raise Exception(f"Error starting scroll: {response.text}")


# Function to continue scrolling and fetch more results
def continue_scroll(scroll_id):
    url = f"{BASE_URL}/_search/scroll"
    data = {"scroll": "1s", "scroll_id": scroll_id}  # Scroll timeout (adjust as needed)
    response = requests.post(url, headers=headers, data=json.dumps(data))
    if response.status_code == 200:
        return response.json()
    else:
        raise Exception(f"Error during scroll: {response.text}")


# Main function to retrieve all data
def retrieve_all_data(query, max_results=10000):
    # Start the scroll to retrieve the first batch of data
    initial_response = start_scroll(query)
    scroll_id = initial_response["_scroll_id"]
    hits = initial_response["hits"]["hits"]

    # Process the initial batch of results
    print(f"Retrieved {len(hits)} records")

    # Keep fetching more data as long as there are results to fetch
    while len(hits) > 0 and len(hits) < max_results:
        # Continue scrolling and fetch more records
        scroll_response = continue_scroll(scroll_id)
        hits = scroll_response["hits"]["hits"]
        scroll_id = scroll_response["_scroll_id"]
        print(f"Retrieved {len(hits)} more records")

        # Here you can process the data as you wish (e.g., save to file, print, etc.)
        for hit in hits:
            print(hit["_source"])  # Print the record data (adjust as needed)

        # Add delay to avoid rate limits (optional, adjust the time as needed)
        time.sleep(1)

    print("Data retrieval completed.")


# Example query (adjust as needed)
query = {
    "size": 200,
    "query": {"match_all": {}},  # You can adjust the query based on your needs
}

# Call the function to retrieve all data
retrieve_all_data(query)
