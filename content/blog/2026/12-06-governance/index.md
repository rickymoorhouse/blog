---
atUri: at://did:plc:r53zv4vpzeihop3aliwyejlu/site.standard.document/3n43gtodbo22i
category: technical
date: 2026-12-06T11:30:00Z
featured: path.jpg
layout: blog
slug: api-goverance-you-want
summary: The hard part of implementing an API governance programme isn't the technology,
  it's making it something people want.
tags:
- architecture
- api
title: API governance that teams actually want
---
Governance means a lot of things to different people and it often gets a bad name because it brings with it thoughts of review boards, tick-box exercises and a central team that seems to exist to say no to things.

It doesn't have to be like this - when it's done well governance can actually streamline and simplify. It can support teams building and maintaining APIs across an organisation, cutting duplicated effort so each team isn't reinventing the wheel. Governance can help you build an API programme where disparate teams can deliver quality APIs consistently.

![image: Follow the path](path.jpg)

The tricky part that I'm going to focus on here isn't the standards themselves, it's getting people to want them.

My colleague Chris Phillips has already written the fuller picture of [what API governance looks like across the lifecycle](https://chrisphillips-cminion.github.io/apiconnect/2026/11/29/api-governance-enabling-scale.html) and we covered the [API development factory model](https://chrisphillips-cminion.github.io/apiconnect/2026/11/30/api-development-factory.html) for scaling delivery. I won't repeat that here. Instead, I will focus on the people side: how to introduce governance in a way that feels like help, not interference.

## What governance feels like when it works

When governance is working well it feels like an easy path with clear defaults, patterns that already solve their problem and checks that catch mistakes before they cause an incident.

This only happens if the people building APIs are involved in shaping the guardrails. This involvement makes the standard feel like a shortcut rather than a constraint. The aim here is to make the compliant path the easier and faster way to build.

## Three core principles

The three key principles I would consider to make this work without becoming a central approval bottleneck are:

- **Clarity over control** - make the guardrails clear and understandable so they are easy to follow - this drives change with much less friction than rigid blocking controls. It helps teams building APIs to understand what good looks like up front.
- **Automation over bureaucracy** - No-one enjoys filling out long checklists to validate what has been done, so build automation around your standards to streamline this. Templates that can be used as a starting point, automated rulesets for easy checking and pipelines that drive this. Not everything can be automated, so save human review for the decisions that need judgement, like breaking changes or exceptions, and let automation handle the rest.
- **Consistency over perfection** - Having a set of APIs that work in a similar way reduces the burden for consumers going between them - focus on being consistent in how things work and are structured. Don't hold off until you have the perfect plan, start small and iterate.

## Start from a real problem

To implement this I would start small - picking a clear recurring problem that is already causing friction or something teams are complaining about. Maybe error responses are inconsistent. Maybe authentication is configured differently for each API. Maybe consumers keep asking the same questions when integrating.

If you can pick a recurring pain point and show the shared pattern will make it go away, this will give you momentum. Imagine several teams are creating APIs, where each handles errors differently. One returns only an HTTP status, another returns an error code that consumers have to look up in the documentation, and a third gives useful resolution details but returns 200 OK even when the request has failed. That inconsistency is a daily annoyance for consumers and a great place to start.

Agree a standard built from the useful parts that already exist. [RFC 9457 Problem Details](https://www.rfc-editor.org/rfc/rfc9457) is a useful reference but we don't want a specification for its own sake. We want to give every consumer the same thing - a clear status, a stable code and enough information to know how to resolve the error.

Add the pattern to an OpenAPI template, create a couple of automated checks and help the first teams adopt it. Once the templates and checks are working for the initial teams, make them available across the organisation. Then find the next pain point and repeat.

## Handling resistance

Teams may well see governance as extra work - especially if it's newly introduced and unclear. Those concerns are an opportunity to see where your standards are unclear or the tooling is awkward or where the process is solving a problem the team doesn't actually have.

It might help to ask questions such as:

- What is slowing you down right now that a shared pattern could fix?
- Which of these checks feel useful, and which feel like admin?
- Where are you having to make a decision that someone else has already made?

The answers can show you what to simplify and what to keep. If a rule is hard to follow, that's a sign it needs better tooling - a shared policy or template. If you find the rule doesn't map to a real problem - do you still need it or could it be dropped?

Building for a gradual transition also helps. Existing APIs don't need to change immediately - provide a migration path that lets teams see the benefit and let the standard spread because it works.

## Governance is a product, not a police force

Think of governance as a product the platform team offer to teams. Teams are its users who provide feedback which influences the roadmap. Its success shows in how many teams choose to use it.

This means listening to the feedback, continually checking that the standards are reducing toil and being prepared to drop those that are no longer helping. It also means recognising and sharing success. If the API governance saves a team time - have them share this with other teams. Word of mouth spreads adoption far better than a mandate.

## The hardest part is the people

Good governance systems are not really a technical challenge. The tools and patterns are well understood and documented. The hard part is building trust with the teams that are building within it day by day.

Start small, solve real problems, automate the obvious checks, and treat resistance as useful feedback. If you can make governance feel like the fastest way to do the right thing, you won't need to enforce it. Teams will choose it.