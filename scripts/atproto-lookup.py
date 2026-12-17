import datetime
import os
import re
import subprocess

from atproto import Client
import click
import yaml
import requests

# Publication record
BLOG_DID = 'at://did:plc:r53zv4vpzeihop3aliwyejlu/site.standard.publication/3mos5q3a7jf2w'

def lookup_documents(agent, url):
    try:
        response = agent.com.atproto.repo.list_records({
            'repo': agent.me.did,
            'collection': 'site.standard.document',
        })
        for record in response['records']:
            if record.value['canonicalUrl'] == url:
                return record.uri
    except Exception as error:
        print('Failed to get documents:', error)
    return None

@click.command()
def main():
    """ Main function to update publication. """

    agent = Client()

    # load credential from env variables
    password = os.environ.get('ATPROTO_APP_PASSWORD')
    handle = os.environ.get('ATPROTO_APP_HANDLE')
    agent.login(handle, password)

    record = lookup_documents(agent, 'https://rickymoorhouse.uk/blog/2026/mcp-ponderings')
    print(record)

if __name__ == '__main__':
    main()
