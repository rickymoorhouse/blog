---
title: "Tell your consumers how close they are to their rate limit"
date: 2026-12-07T13:55:00+01:00
category: technical
summary: "How Nano Gateway and DataPower API Gateway expose rate-limit usage and retry timing through response headers, and how to document those headers in OpenAPI."
tags:
  - api
  - apiconnect
  - nano-gateway
hideImages: true
featured: featured-card.png
---

You've rate limited your APIs, configured the limits in your gateway plans and shown them to your consumers as they subscribe.  How does a client know how it's doing against the rate-limit or how long to wait before retrying? If you don't provide any way for the client to determine this it will have to guess and may keep retrying until a request succeeds or give up and treat the 429 as a sign to try your competition.

## Configure your API Gateway to tell the clients.

Typically rate limits would be controlled by your API Gateway so it makes sense that the gateway is the one to tell the clients how close they are to the limit.  Sometimes this is provided by default other times you need to specifically configure it.


## Nano Gateway

For the Nano Gateway you will find the setting within your API Product definition in API Studio. Under Extension, if you select `DataPower Nano Gateway` this can be set in the Response headers field under Quota Service.  If you're editing the yaml directly you will want something like:

```yaml
spec:
# other product content
  extensions:
    dp-nano-gateway:
      apiVersion: api.ibm.com/v1
      spec:
        api-set:
          isEnabled: false
        quotaService:
          responseHeaders: standard
```

- **standard** follows the usual convention of `X-RateLimit-`, with a set of headers per rate-limit. For example:

```shell
   HTTP/2 200
   x-ratelimit-limit: name=api-daily,100
   x-ratelimit-limit: name=api-monthly,10000
   x-ratelimit-remaining: name=api-daily,97
   x-ratelimit-remaining: name=api-monthly,9988
```

- **combined** will set them in the same way as DataPower API Gateway with all limits collapsed into one header per name. For example:

```shell
   HTTP/2 200
   x-ratelimit-limit: name=api-daily,100;name=api-monthly,10000;
   x-ratelimit-remaining: name=api-daily,97;name=api-monthly,9988;
```

For both formats when you have hit the limit and get a 429, you will also get `x-ratelimit-reset` and `retry-after` to let you know when the rate limit resets and how long in seconds to wait to retry the call. 

## DataPower API Gateway

When used with API Connect, DataPower API Gateway returns rate-limit details by default in the **combined** format shown above. The DataPower documentation explains how to suppress these headers at the gateway level.

## Detail this in your OpenAPI specification

Consumers can see these headers by testing the API, but documenting them in your API contract shows that they are intentional and supported. This lets consumers rely on them in their clients, and helps AI agents know to look for them. For Nano Gateway’s standard setting, the OpenAPI definition could look like this:

```yaml
    get:
      responses:
        '200':
          description: Default Response
          headers:
            X-RateLimit-Limit:
              $ref: '#/components/headers/XRateLimitLimit'
            X-RateLimit-Remaining:
              $ref: '#/components/headers/XRateLimitRemaining'
        '429':
          description: >-
            Rate limit exceeded — 3 requests are allowed per 5-minute window.
            Retry after the number of seconds indicated by the Retry-After
            header.
          headers:
            X-RateLimit-Limit:
              $ref: '#/components/headers/XRateLimitLimit'
            X-RateLimit-Remaining:
              $ref: '#/components/headers/XRateLimitRemaining'
            X-RateLimit-Reset:
              $ref: '#/components/headers/XRateLimitReset'
            Retry-After:
              $ref: '#/components/headers/RetryAfter'
components:
  headers:
    RetryAfter:
      description: >-
        Number of seconds until the current rate limit window resets.
      schema:
        type: integer
        example: 4
    XRateLimitLimit:
      description: >-
        The rate limit applied to this API, in the form
        `name=<limit-name>,<maximum-requests-per-interval>`.
      schema:
        type: string
      example: name=rate-limit,3
    XRateLimitRemaining:
      description: >-
        Requests remaining in the current rate limit window, in the form
        `name=<limit-name>,<remaining-requests>`.
      schema:
        type: string
      example: name=rate-limit,2
    XRateLimitReset:
      description: >-
        Seconds remaining until the rate limit window resets, in the form
        `name=<limit-name>,<seconds>`. Only returned when the rate limit has
        been exceeded (HTTP 429).
      schema:
        type: string
      example: name=rate-limit,4
```

## Considerations

It is possible that these headers may change if you move between API Gateways so if you are committing to providing them to your consumers you would want to ensure any changes are highlighted as specification updates. Some client code may only read the first occurrence of a header. If you need to support multiple rate limits, the combined format avoids repeated headers, although clients will need to parse its value.