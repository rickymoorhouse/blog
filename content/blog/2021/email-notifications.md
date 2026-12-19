---
link: https://community.ibm.com/community/user/integration/blogs/ricky-moorhouse1/2021/07/05/custom-notifications
title: Custom e-mail notifications for your provider organisation
date: 2021-07-05
category: technical
archive: full
summary: "How to customise API Connect’s provider-organisation emails, including developer sign-up and subscription approvals."
publication: IBM Community
contentType: article
atUri: "at://did:plc:r53zv4vpzeihop3aliwyejlu/site.standard.document/3moswe6nucy23"
---

One of the really useful but somewhat hidden features available in API
Connect is the ability to customise the e-mail notifications that it
will send to you and your developers at the provider organisation
level - allowing you to have different notifications for different
audiences across your provider organisations however you manage your
environment.  This is particularly key in reserved instance as the
global settings in Cloud Manager are managed by the API Connect team.

For example, you could update the notification for new subscriptions
requiring an approval (task-subscription-request) to include guidance to
your approvers on what to look for in deciding to approve or links to a
documented guide. You might also want to adjust the e-mails sent to new
developers signing up to your APIs (sign-up) so that it better reflects
your brand messaging.

Here's how to do it:

- Click through to your provider organisation from the IBM Cloud console
  (for v2018 Reserved or On Premise, log into API Manager and select
  your provider organisation)

- Select Manage Settings, then Notifications and then turn on the
  "Customise notification templates" option.

- You will then see the different notification templates you can
  customise - click on the one you want to update:

![](https://dw1.s81c.com/IMWUC/MessageImages/6fdefbf1f83a46c9bf313b02bff985d7.png)

For more details on the notification customisation, including how to
manage them via the CLI,  see the [API Connect
documentation.](https://www.ibm.com/docs/en/api-connect/10_reserved_instance?topic=access-configuring-notifications)