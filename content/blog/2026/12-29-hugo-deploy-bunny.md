---
title: Getting Hugo deploy working with Bunny Storage
date: 2026-12-29T08:00:00
slug: hugo-deploy-bunny-storage
layout: blog
category: technical
tags:
  - blog
  - hugo
  - bunny
  - s3
summary: "I wanted to simplify how I publish this site. Having just uploaded it to Bunny Storage, why did Hugo want to delete 1,059 files?"
hideImages: true

connections:
 - ref: /projects/blog/
 - ref: /blog/2026/adding-socialspec-to-my-site/
   note: Where the JSON content types came in
---

Having successfully deployed this site to [Bunny Storage](https://bunny.net/storage/) using `hugo deploy`, I ran it again with `--dryRun`. I was expecting it to tell me there was nothing to do.

```text
Identified 0 file(s) to upload, totaling 0 B, and 1059 file(s) to delete.
```

I was quite pleased at this point that Hugo has a limit on the number of files it'll delete in one go! The default is 256 but you can change it in the config or with `--maxDeletes` on the CLI (`-1` disables the limit).

<!--more-->

I'd been using an old third-party github action and started to move to the command line version of [Cyberduck](https://cyberduck.io/) to upload the site over FTPS. Whilst this worked well for getting files onto the site, if I renamed a post or removed a photo I'd still have the old one there as well. [Hugo's deploy already handles deleting orphaned files](https://gohugo.io/hosting-and-deployment/hugo-deploy/) when you're deploying to S3, so this is one of the key advantages I was looking for through moving to `hugo deploy`.

In July, Bunny announced their public preview of S3 compatibility and since then I'd been considering taking advantage of this to simplify the deployment process for this site using Hugo's deploy function. I decided to build this with a separate bucket and pull zone so I could just switch the pull zone over once all was validated.

The steps to set this up are straightforward:

- **Create a new storage bucket**, making sure to enable S3 compatibility - this cannot be enabled on an existing bucket, so a new one is needed.
- **Set up a preview pull zone** pointing to the new storage bucket
- **Configure Hugo** with the deployment target - my config.yaml at this point looked like this:

```yaml
deployment:
  invalidateCDN: false
  targets:
  - name: "preview"
    url: "s3://<bucket>?region=uk&endpoint=https://uk-s3.storage.bunnycdn.com&awssdk=v2&use_path_style=true&disable_https=false"
```

- `use_path_style` isn't strictly necessary as in August Bunny added virtual hosted-style support.
- `invalidateCDN` is set to false as Hugo doesn't have built-in support to purge the Bunny pull zone (it does for other CDNs) so that has to be done afterwards like this:

```sh
curl --fail --silent --show-error --header "AccessKey: $BUNNY_API_KEY" \
    --header 'Content-Type: application/json' --data '{}' \
    "https://api.bunny.net/pullzone/$zone_id/purgeCache"
```

`$BUNNY_API_KEY` is the account-level key from the Bunny dashboard which can be scoped to just Purge CDN Pull Zones. `$zone_id` can be found from the pull zone page in the dashboard.

## Building and deploying

You'll need a version of Hugo built with deploy support. You can check whether you've got this already by looking for `+withdeploy` in the output from `hugo version`.

The name of the Storage Zone crops up twice. It's the bucket name in the URL and it's also your access key ID (hence both use the `<bucket>` placeholder here). The secret access key is the password for that Storage Zone. I've got mine in the Keychain on my Mac so I can do the following:

```bash
export AWS_ACCESS_KEY_ID=<bucket>
export AWS_SECRET_ACCESS_KEY="$(security find-generic-password -s bunny-s3-preview -w)"

hugo --baseURL https://<pull-zone>.b-cdn.net/ --destination .preview/bunny
hugo deploy --target preview --destination .preview/bunny --dryRun
```

And that's where the 1,059 came from.

## So what was it going to delete?

Looking down the list there were some fairly worrying entries, including `blog/` and `blog/2026/`. There were also rather a lot of pages of my microblog.

To see what was going on I tried uploading just two files to a new directory in the preview bucket using the S3 API. Listing the objects in the bucket I got four entries back.

```text
marker-test/                   0
marker-test/child.txt         13
marker-test/nested/            0
marker-test/nested/child.txt  20
```

For each directory Bunny had created a zero-byte object with a name ending in `/`. Hugo had a file locally corresponding to each of the two text files, but nothing corresponding to either of the directory markers. So as far as Hugo was concerned there were two objects on the remote site which needed deleting.

I did also try deleting `marker-test/` to see what would happen to the files underneath it. Both files were still there and I could read the contents of both of them.

Bunny support confirmed that creating these markers is intentional and is a quirk of the underlying storage system. The problem for me was that once I got over the limit of 256, Hugo would skip **all** the deletes, including the files I actually wanted to remove.

I was beginning to think I was going to end up writing another script to handle deletions, which rather defeated the object of using `hugo deploy` in the first place. Fortunately all I needed to add to each deployment target was

```yaml
exclude: "**/"
```

This matches anything that ends in `/` so is limited to the directory markers - real files end in a filename not a slash.

I ran the same build against the preview bucket with and without the exclusion. On this occasion there were 27 proposed deletions, eight of which were directory markers. With the exclusion I got exactly the same 153 uploads and the 19 files I wanted to delete, including files several directories down.

## When is a JSON file a feed?

When I [added SocialSpec to the site](/blog/2026/adding-socialspec-to-my-site/) I'd defined a custom output format for JSON Feed. I was pleased to see that `feed.json` was being served as `application/feed+json`. I was slightly less pleased to find that so was `flights.json`, which I use to plot flights on a map. My custom media type claimed the json suffix for `application/feed+json` so Hugo was deploying every `.json` file with that type. I needed to override it for the other JSON files.

You can specify the content type as part of the deployment configuration. Hugo uses the first matcher that matches the filename, so I've put the more specific ones first. Here's an extract from mine.

```yaml
mediaTypes:
  application/feed+json:
    suffixes: ["json"]
# ...
deployment:
  matchers:
    - pattern: '^feed\.json$'
      contentType: application/feed+json
    - pattern: '^activitypub/index\.json$'
      contentType: application/activity+json
    - pattern: '\.json$'
      contentType: application/json
```

One thing to bear in mind if you change these after you've uploaded the files is that the contents of the files haven't changed. I had to add `force: true` to the relevant matchers for one deployment to get the new content types picked up.

With the build and deploy working and the deletions cleared up, I could do a full review of the preview site. This was successful so I then repeated the process with a new production storage bucket and switched the pull zone over. Now instead of depending on different approaches to deploy in GitHub Actions or locally I have reduced the dependencies that are needed to publish.
