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

def lookup_documents(agent):
    try:
        response = agent.com.atproto.repo.list_records({
            'repo': agent.me.did,
            'collection': 'id.sifa.profile.presentationDelivery',
        })
        for record in response['records']:
            v = record.value
            #print(f"---\ntitle: {v.title}\ndate: {v.date}\n---\n\n{v.eventName}\n\n{v.location}\n\n")
            print(f"### {v.title}\n\n {v.date} | {v.eventName}, {v.location} \n")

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

    lookup_documents(agent)


if __name__ == '__main__':
    main()
