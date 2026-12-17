---
atUri: at://did:plc:r53zv4vpzeihop3aliwyejlu/site.standard.document/3n4uxg3fhaa2b
title: "Using OAuth Security Policies with the DataPower Nano Gateway"
date: 2026-12-17T16:35:00Z
layout: blog
category: technical
tags:
  - api
  - nanogateway
  - apiconnect
summary: "How to configure OAuth token validation and backend TLS authentication for a browser-based application using the IBM DataPower Nano Gateway."
---

Over the last week I've been building a simple dashboard app to help us track region and version usage. The data it uses is already available over mTLS with client certificates managed by the SRE team. Previously when I'd used these data sources I'd either used the certs directly or built a server-side component that made the backend call and converted the response into a display-ready format.

I wanted a browser-based dashboard without exposing the client certificates used to access our internal data services. Instead of adding a separate backend-for-frontend service, I used the DataPower Nano Gateway to receive the browser requests, validate the user’s OAuth token, and call the backend using a gateway-managed TLS client profile.

The overall architecture looks like this:

{{< photofull src="architecture.svg" themed="true" alt="OAuth authentication architecture using the DataPower Nano Gateway" >}}

The Single Page Application uses Authorization Code with PKCE to enable the browser to obtain the access token so that it can then be used for subsequent calls to the gateway. This blog post will focus on the gateway setup using the Nano Gateway.

## Configure the OAuth provider

First you need to create the OAuth Provider within API Manager (**Resources**, **OAuth Providers**, **Add**, **Third-party OAuth Provider**) with **DataPower Nano Gateway** as the gateway type because it is specific to a gateway type. Most of the configuration is under the Endpoints page. You will want OAuth Configuration set to **Remote**, and the other settings will be specific to your provider. In my example using IBM Security Verify it looks like this:

| Field | Value |
|---|---|
| OAuth Configuration | Remote |
| Authorization URL | `https://{tenant}.verify.ibm.com/v1.0/endpoint/default/authorize` |
| Token URL | `https://{tenant}.verify.ibm.com/v1.0/endpoint/default/token` |
| Introspect URL | `https://{tenant}.verify.ibm.com/v1.0/endpoint/default/introspect` |
| TLS profile | Default TLS client profile |
| Security | Basic authentication |
| Basic authentication username | client id from Verify application registration |
| Basic authentication password | client secret from Verify application registration |
| Enable body credentials | On, as Verify expects the credentials to be in body fields |
| Credentials id field name | client_id |
| Credentials secret field name | client_secret |
| OAuth specification version | OAuth2.0 |

For scopes, the Authorize policy's requiredScopes list matches against the scopes returned in the provider's introspection response. Each entry pairs a provider name with an array of scopes, and the gateway validates that the token carries all of the specified scopes (using an implicit logical AND).

## Enable the provider in your catalog

From the API Manager catalog settings you will need to enable the OAuth providers and the TLS Client profiles that will be used. If you are using spaces, this is set in the space settings instead. If these aren't available in the catalog when you publish you will encounter errors. 

## Add the policies to your policy sequence

In the Nano Gateway, API Security lives within the assembly policies rather than separately as it is in the DataPower API Gateway.  You have three built-in policies which are used in sequence:

1. **Extract Identity** pulls the access token out of the request and is configured to read the token from the specified request header (for example `Authorization`) and stores it in context.
2. **Authenticate** validates that token with the configured OAuth provider referenced in the policy.
3. **Authorize** checks the authenticated identity, for example the token's issuer and
required scopes (which need to match what is in the provider configuration). The issuer claim `issClaim` is optional so you can leave it out if not needed.

A simplified policy configuration looks like this:

```yaml
kind: ExtractIdentity
apiVersion: api.ibm.com/v1
metadata:
  name: extract-identity-oauth2
  namespace: default
  version: 1.0
spec:
  oAuth2:
    httpHeader:
      name: Authorization
---
kind: Authenticate
apiVersion: api.ibm.com/v1
metadata:
  name: authenticate-oauth2
  namespace: default
  version: 1.0
spec:
  operation:
    oauth2:
      providers:
        - "my-oauth-provider"
---
kind: Authorize
apiVersion: api.ibm.com/v1
metadata:
  name: authorize-oauth2
  namespace: default
  version: 1.0
spec:
  operation:
    oauth2:
      requiredScopes:
        - provider: "my-oauth-provider"
          scopes:
            - "read:user"
```

Once you have all these in place you can publish your API and try it out. If things don't work as expected, read on for some troubleshooting tips from my experience.

## Troubleshooting

I encountered several problems when trying this for the first time. Some produced obvious errors; others required inspecting the logs.

If you get an error from the API, the next place to look is the Runtime logs. I usually use `stern dpn` to watch the logs in my Nano Gateway namespace while testing, especially when I'm using scale to zero.

### Runtime logs

`Unauthorized request: Unsupported security stage for OAuth2 authorization` - check you have all the security policies and in the right order - in my case I had accidentally missed Authenticate entirely! It could also be caused by an error in the earlier policies or multiple Authorize policies in the same API.

`OAuth provider was not found` - check that an OAuthProvider with the name from the logs exists in the Kubernetes namespace and that there isn't a mismatch between the provider configuration and your policy definitions. If there's one there but it doesn't match you can update and republish - if it's not there at all then check the gateway proxy logs.

### Gateway proxy logs

```
Error: while processing oauth_provider: ApiError: OAuthProvider.nano.datapower.ibm.com
"my-oauth-provider-<hash>" is invalid: spec: Invalid value: spec requires either remote
or jwtProvider, both cannot be null
(code 422, reason "Invalid", cause "FieldValueInvalid", field "spec")
```
The OAuthProvider for the Nano Gateway has its own Kubernetes custom resource which the spec requires at least one of remote or jwtProvider; if both are missing or null, Kubernetes returns this 422 error when the proxy tries to create it. The proxy handles communication with API Manager and creates the Nano Gateway resources so you see this error there. In my case I'd somehow got this saved incorrectly, recreating the resource worked fine so not sure on the cause of my original issue.