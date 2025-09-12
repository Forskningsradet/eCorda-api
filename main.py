import os
import time
import json
import csv
import requests


def fetch_access_token(client_id: str, client_secret: str) -> tuple[str, str]:
    """Fetch an access token used for the current session.

    Ecorda API requires credentials. Credentials are used to
    fetch an access token which is used for the current API
    session.

    Args:
        client_id: Client ID used to access the token.
        client_secret: Client secret used to access the token.

    Returns:
        Tuple with 1. Access token as a string.
        2. Duration of the access token as integer.
    """
    token_url = 'https://api.tech.ec.europa.eu/token'

    credential_data = {
        'client_id': client_id,
        'client_secret': client_secret,
        'grant_type': 'client_credentials'
    }

    response_data = requests.post(url=token_url, data=credential_data)
    response_data = response_data.json()

    if not response_data:
        print('Unable to fetch access token.')
        raise ValueError

    access_token = response_data['access_token']
    expires_in = response_data['expires_in']

    return access_token, expires_in


def pull_data(client_id: str,
              client_secret: str,
              resource: str,
              framework: str) -> iter:
    """Function used to pull the data through Ecorda.

    Collect the desired data given resource and framework.
    Data is gathered by iterating through pages.

    Args:
        client_id: Client ID used to access the token.
        client_secret: Client secret used to access the token.
        resource: Ecorda resource to be collected.
        framework: EU framework.

    Returns:
        Each row as a dictionary.
    """
    page_size = 1000

    url = f'https://api.tech.ec.europa.eu/ecorda_api/{resource}'

    access_token, expires_in = fetch_access_token(client_id, client_secret,)

    token_headers = {'Authorization': 'Bearer ' + access_token}

    # Timer used to monitor the experation time of the token
    start_time = time.time()

    params = {
        'size': page_size,
        'framework': framework
    }

    response_data = requests.get(url=url, params=params, headers=token_headers)
    response_data = response_data.json()

    if 'metadata' not in response_data:
        print('Metadata not found in response data from auth request.')
        raise ValueError

    metadata = response_data['metadata']

    first_page = int(metadata['firstPage'])
    last_page = int(metadata['lastPage'])

    for page_number in range(first_page, last_page + 1):
        # Verify that the token has not expired
        # If it is close to expiering, attempt to fetch a new one
        if (time.time() - start_time + 30) > expires_in:
            access_token, expires_in = fetch_access_token(client_id, client_secret)
            token_headers = {'Authorization': 'Bearer ' + access_token}

        params = {'pageNumber': page_number, 'size': page_size}
        resource_data = requests.get(url=url, params=params, headers=token_headers)
        resource_data = resource_data.json()

        resource_data = resource_data['data']
        resource_data = [{k.lower(): v for k, v in data.items()} for data in resource_data]

        yield from resource_data


def main():
    with open('credentials.json', 'r') as f:
        credentials = json.load(f)

    with open('ecorda_data.json', 'r') as f:
        ecorda_data = json.load(f)

    output_folder = 'output'
    os.makedirs(output_folder, exist_ok=True)

    for data in ecorda_data:
        parameters = {
            'client_id': credentials['client_id'],
            'client_secret': credentials['client_secret'],
            'resource': data['ecorda_resource'],
            'framework': data['ecorda_framework']
        }

        filename = output_folder + '/' + data['ecorda_resource'].replace('/', '_') + '.csv'

        f = open(filename, 'w', encoding='utf-8', newline='')

        # First row is used to set the headers
        rows = pull_data(**parameters)
        first_row = next(rows)
        writer = csv.DictWriter(f, first_row.keys())
        writer.writeheader()
        writer.writerow(first_row)

        print(f'Fetching data from {data["ecorda_resource"]}')

        for row in rows:
            writer.writerow(row)

        f.close()


if __name__ == "__main__":
    main()
