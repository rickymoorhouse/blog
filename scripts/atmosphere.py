import json
import os
import re
from functools import lru_cache

import publication_state

import click
import yaml

# Publication record
BLOG_DID = 'at://did:plc:r53zv4vpzeihop3aliwyejlu/site.standard.publication/3mos5q3a7jf2w'

def strip_markdown(text):
    """ Strip markdown formatting from text, 
        leaving the plain text content. """

    text = re.sub(r'#{1,6}\s+', '', text)
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'__(.+?)__', r'\1', text)
    text = re.sub(r'\*(.+?)\*', r'\1', text)
    text = re.sub(r'_(.+?)_', r'\1', text)
    text = re.sub(r'~~(.+?)~~', r'\1', text)
    text = re.sub(r'\[(.+?)\]\(.+?\)', r'\1', text)
    text = re.sub(r'\[(.+?)\]\[.*?\]', r'\1', text)
    text = re.sub(r'\[(.+?)\]\[\]', r'\1', text)
    text = re.sub(r'!\[.*?\]\(.+?\)', '', text)
    text = re.sub(r'`{3}.*?`{3}', '', text, flags=re.DOTALL)
    text = re.sub(r'`(.+?)`', r'\1', text)
    text = re.sub(r'>\s+', '', text)
    text = re.sub(r'^[\s]*[-*+]\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'^[\s]*\d+\.\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'^---+$', '', text, flags=re.MULTILINE)
    text = re.sub(r'^\*\*\*+$', '', text, flags=re.MULTILINE)
    return text.strip()


def model_error(response):
    try:
        detail = response.json()
    except ValueError:
        detail = response.text
    if isinstance(detail, dict):
        detail = detail.get("error") or detail.get("message") or detail.get("detail")
    if isinstance(detail, dict):
        detail = detail.get("message")
    return str(detail or response.reason).strip()[:500]


def chat_completion(url, payload):
    import requests

    model = payload["model"]
    response = requests.post(url, json=payload, timeout=120)
    if response.ok:
        return response
    detail = model_error(response)
    error = f"Generation failed for {model} at {url} (HTTP {response.status_code}): {detail}"
    if (response.status_code not in (400, 404) or "model" not in detail.lower()
            or "not found" not in detail.lower() or not url.endswith("/chat/completions")):
        raise click.ClickException(error)

    # llama.cpp can expose a GGUF repository only under its quantised model IDs.
    try:
        listing = requests.get(url.removesuffix("/chat/completions") + "/models", timeout=5)
        listing.raise_for_status()
        choices = sorted({m["id"] for m in listing.json()["data"] if m["id"].startswith(model + ":")})
    except (requests.RequestException, ValueError, TypeError, KeyError, AttributeError) as exc:
        raise click.ClickException(f"{error}. Could not read available model IDs.") from exc
    if not choices:
        raise click.ClickException(f"{error}. Check LLM_MODEL against the server's model list.")
    if len(choices) > 1:
        raise click.ClickException(f"{error}. Set LLM_MODEL to one of {', '.join(choices)}")
    selected = choices[0]
    click.echo(f"Using the only matching model: {selected}")
    response = requests.post(url, json={**payload, "model": selected}, timeout=120)
    if not response.ok:
        raise click.ClickException(
            f"Generation failed for {selected} at {url} (HTTP {response.status_code}): {model_error(response)}")
    return response


def social_text(post_text, url):
    """ Generate a short teaser post for social media from the post file. """
    import requests
    click.echo(click.style('Generating social media text...', fg='blue'))
    llm_url = os.environ.get('LLM_URL', 'http://localhost:9931/v1').rstrip('/')
    if llm_url.endswith('/v1/chat'):
        llm_url += '/completions'
    elif llm_url.endswith('/v1'):
        llm_url += '/chat/completions'
    elif llm_url.count('/') == 2:
        llm_url += '/v1/chat/completions'
    llm_model = os.environ.get('LLM_MODEL', 'ggml-org/gemma-4-E4B-it-GGUF:Q8_0')
    budget = max(1, 300 - len(url) - 2)
    payload = {
        "model": llm_model,
        "messages": [
            {
                "role": "user",
                "content": f"""
                Read the attached post and provide me a short teaser post
                for social media that will entice people to read the full post.
                Write one short sentence of at most {budget} characters including spaces.
                Aim for about {max(1, budget // 8)} words. The link will be added separately.
                Return just the teaser without a URL or quotation marks.
                Do not use hashtags or emojis. My style is personal,
                approachable and friendly. Retain the tone of the post.
                Avoid using the words 'learn', 'click here' or 'read more'.
                I do not want this to sound like marketing copy, but rather
                a personal recommendation. Only return a single option.
                \n---\n""" + post_text
            }
        ]
    }
    if "gemma-4" in llm_model.lower() and "localhost:9931/" in llm_url:
        payload["chat_template_kwargs"] = {"enable_thinking": False}
    try:
        response = chat_completion(llm_url, payload)
        teaser = response.json()['choices'][0]['message']['content']
    except requests.RequestException as error:
        raise click.ClickException(f'Generation failed for {llm_model} at {llm_url}: {error}') from error
    except (KeyError, IndexError, TypeError, ValueError) as error:
        raise click.ClickException('Unexpected chat completion response.') from error
    if not isinstance(teaser, str) or not teaser.strip():
        raise click.ClickException('Model returned empty post text.')
    return teaser.strip()


def login(*, handle=None, password=None):
    try:
        from atproto import Client
    except ImportError as error:
        raise click.ClickException("Install atproto or use venv/bin/python to publish.") from error
    password = password or os.environ.get('ATPROTO_APP_PASSWORD')
    handle = handle or os.environ.get('ATPROTO_APP_HANDLE')
    if not handle or not password:
        raise click.ClickException("Set ATPROTO_APP_HANDLE and ATPROTO_APP_PASSWORD to publish.")
    agent = Client()
    agent.login(handle, password)
    click.echo(f"Signed in as {agent.me.handle}")
    return agent


def publish_items(post, event_id, commit, focused, suggest):
    from atmosphere_preview import select_items
    from bluesky_publish import publish as publish_bluesky
    from reading_publish import (CAT, EVENTS, clean_targets, publish_document, publish_book,
                                 records_json, stage_metadata)

    items, files = select_items(post, event_id, commit, publishing=True)
    if not items:
        click.echo("No eligible items. Stage your changes or select --post or --event.")
        return
    account = lru_cache(maxsize=1)(login)
    clean_targets(files)
    pages = publication_state.deployed()
    for item in items:
        status = publication_state.check_item(item, files, pages)
        if status != "Live":
            click.echo(f"Skipped {item.event_id or item.path} · Website {status}. "
                       "Syndication requires a verified live version.")
            continue
        item.heading()
        if item.reading:
            work, event = item.reading
            click.echo(f"{work['title']} by {work['author']} · finished")
        if focused:
            if item.body:
                publish_bluesky(item, files, account, suggest, focused=True)
            else:
                click.echo("No microblog post. Skipping Bluesky.")
            continue
        if item.body:
            click.echo(item.body)
            if publication_state.supports_standard_site(item.path) and click.confirm(
                    "Publish a public Standard.site document?", default=True):
                agent = account()
                clean_targets(files)
                changes = publish_document(agent, BLOG_DID, strip_markdown, item, files[item.path])
                stage_metadata(files, changes)
                click.echo("Standard.site document up to date.")
            publish_bluesky(item, files, account, suggest)
        if item.reading and click.confirm("Syndicate to BookHive now?"):
            agent = account()
            clean_targets(files)
            if publish_book(agent, work, event, item.body.partition("\n\n")[2].strip()):
                catalogue, events = (json.loads(files[p]) for p in (CAT, EVENTS))
                catalogue[event["book"]] = work
                events[item.event_id] = event
                stage_metadata(files, {CAT: records_json(catalogue), EVENTS: records_json(events)})
                click.echo("BookHive up to date.")


@click.command()
@click.option('--pending', is_flag=True, help='Compare finished reads with the public BookHive library.')
@click.option('--offline', is_flag=True, help='With --pending, check local receipts only.')
@click.option('--details', is_flag=True, help='With --pending, show matched and uncertain reads.')
@click.option('--include-undated', is_flag=True, help='With --pending, list year-only reads too.')
@click.option('--publish-bluesky', is_flag=True, help='Only offer Bluesky posts, with confirmation.')
@click.option('--event', 'event_id', help='Publish or retry a reading event by ID from the index.')
@click.option('--post', help='md file for post.')
@click.option('--bluesky', is_flag=True, help='Suggest Bluesky text for an article without sending it to Bluesky.')
@click.option('--use_commit', is_flag=True, help='Use previous commit.')
@click.option('--revision', help='Preview a specific commit. Requires --preview.')
@click.option('--preview', is_flag=True, help='Preview all staged items and destinations without signing in or publishing.')
def main(post, bluesky, use_commit, preview, event_id, revision, publish_bluesky, pending, include_undated, offline, details):
    """Choose Standard.site, Bluesky and BookHive destinations for staged content."""

    if (offline or details) and not pending or (offline and details):
        raise click.UsageError("Use --offline or --details separately with --pending.")
    if include_undated and not pending:
        raise click.UsageError("--include-undated requires --pending.")
    if pending and any((post, event_id, bluesky, publish_bluesky, use_commit, revision)):
        raise click.UsageError("--pending reads the full index. Run it separately from publishing or selection flags.")
    if revision is not None and (not preview or use_commit):
        raise click.UsageError("Use --revision with --preview and without --use_commit.")
    if event_id and (post or bluesky):
        raise click.UsageError("--event cannot be combined with --post or --bluesky.")
    if publish_bluesky and (bluesky or preview):
        raise click.UsageError("Use --publish-bluesky separately from --preview or --bluesky.")
    commit = "HEAD" if use_commit else revision

    def suggest(body, url):
        return social_text(strip_markdown(body), url)

    try:
        if pending:
            from reading_publish import pending_books
            return pending_books(include_undated, None if offline else BLOG_DID.split("/")[2], details)
        if preview or bluesky:
            from atmosphere_preview import preview as show_preview
            return show_preview(post, event_id, commit, suggest if bluesky else None)
        publish_items(post, event_id, commit, publish_bluesky, suggest)
    except (click.ClickException, click.Abort):
        raise
    except (ValueError, yaml.YAMLError, OSError, KeyError, TypeError, AttributeError) as error:
        raise click.ClickException(f"{type(error).__name__}: {error}") from error
    except Exception as error:
        raise click.ClickException(f"Publication incomplete ({type(error).__name__}). "
                                   "Review staged metadata before retrying.") from error


if __name__ == '__main__':
    main()
