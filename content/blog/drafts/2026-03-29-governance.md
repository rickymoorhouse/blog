---
title: How API Governance Helps You Scale Your API Programme
date: 2026-11-29
layout: blog
hideImages: true
featured: lighthouse.jpg
draft: true
tags:
  - architecture
  - api
---

Governance means a lot of things to different people and it often gets a bad name as it represents barriers that get in the way of getting something done. However when it's done well governance can actually streamline and simplify. The goal here is to support more teams building and maintaining APIs without every team having to make decisions from scratch and without creating a central team that becomes a bottleneck. Governance can help you build an API programme where disparate teams can deliver quality APIs consistently.

## What API Governance Actually Is

API Governance is really about forming shared standards with clear ownership. So rather than having to re-invent how things work for every API you have consistency and common patterns which can be referenced for re-use. This enables teams to act independently within understandable guardrails. It makes sure that your organisational security and compliance are covered up front, instead of being a re-work when something doesn't meet them later.

## The Cost of No Governance

Without shared governance you will find APIs that all work differently with different security patterns and object models. As each developer has had to decide how it works for their project without a guide to follow they will inevitably differ. You'll see duplicate work with the same policies being implemented in different ways by different people. Creating and deploying an API will take longer as there are no common patterns and guides to lean on so each one becomes a decision point. This can become a blocker to scaling your platform. It takes longer to deliver business value from a new API and teams find a quicker way through different toolsets across the organisation. These overheads may be manageable for a few APIs but across many teams and consumers begin to take a much bigger toll.

## Core Principles for API Governance

The three key principles I would consider to make this work without becoming a central approval bottleneck are:

- **Clarity over control** - make the guardrails clear and understandable so they are easy to follow - this drives change with much less friction than rigid blocking controls. It helps teams building APIs to understand what good looks like up front. 
- **Automation over bureaucracy** - No-one enjoys filling out long checklists to validate what has been done, so build automation around your standards to streamline this. Templates that can be used as a starting point, automated rulesets for easy checking and pipelines that drive this. Of course not everything can be automated and human-judgement is key in decision making.
- **Consistency over perfection** - Having a set of APIs that work in a similar way reduces the burden for consumers going between them - focus on being consistent in how things work and are structured.  Don't hold off until you have the perfect plan, start small and iterate.

## Implementation at Scale

To implement this I would start small - picking a clear recurring problem such as different error messages or handling authentication differently.  If it's something you are hearing from your consumers that gives it a clear driver as the focus.  Agree together on a baseline for standards that will resolve this then make it simple for teams to adopt with templates and pipeline checks - once this is done, find the next problem to focus on and iterate.

Imagine several teams are creating APIs, and each handles errors differently. One returns only an HTTP status, another returns an error code that consumers have to look up in the documentation, and a third gives useful resolution details but returns 200 OK even when the request has failed.

To agree a standard, I’d start by keeping the useful parts that already exist and comparing them with an established approach, such as RFC 9457 Problem Details. In this case, that might mean a consistent HTTP status, a stable error code, and details that help the consumer understand what to do next. Each team can see how its existing approach contributed to the result.

I’d then add the pattern to an OpenAPI template, with a small set of rules to check the specification. Tests can check that the responses returned by the API follow the same contract. For existing APIs, teams may need a gradual migration so the change doesn’t surprise consumers.

Once the templates and checks are work for the initial teams, make them available across the organisation.

## Handling Resistance

Teams may well see governance as extra work - especially if it's newly introduced and unclear. Those concerns are an opportunity to see where the pain points are and drive improvement and clarity in what you are looking to achieve. As with many things in technology it isn't just about the technical details but how people interact.  Focus on the way governance can save time and effort both for the internal teams and the consumers, but most of all make sure the real pain points are addressed. For example, if teams struggle to apply a rule, that may be an opportunity to have a shared policy or template to make it easier to follow. Building in a gradual transition for existing APIs and showing improvement as being driven through feedback will help in getting teams onboard.

## Conclusion

Good governance lets your API teams focus on the value their API gives the consumer rather than having to make decisions on all the implementation subtleties. Clear expectations are straight forward for teams to follow. Automated pipelines reduce manual effort on checking and testing.  Governance makes good practices easier for teams to follow as your programme grows.
