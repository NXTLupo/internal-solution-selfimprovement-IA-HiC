# Composer check: every deliverable's first composer step, no theme against three Hallmark themes (3 Dec 2026)

What was run: the first composer call of six deliverables on the Looks sample engagement (first-time transit riders), with the real local model (qwen3.8:27b), once with no theme and once in each of three contrasting Hallmark themes. The run stops after that first call. Script: `composer_check.py` in a throwaway container per pair, yielding when the owner was active.

What it checks: the theme's reference (`materials.reference`: voice, range, do-nots, signature devices and the gallery's picture pairs) reaches the composer's prompt, and the model still writes the deliverable.

Result: 24 of 24 pairs ran with no error; the reference reached the prompt in all 18 themed runs. Two defects were found and fixed in `materials.reference` (3 Dec): the instruction "a title short enough to set large" turned the Carnival and Brutal deck titles into topic labels, and Almanac's name became the prototype's product name. The three pairs were run again after the fix; the table shows the new result with the earlier one struck through.

## deck

| Theme | Seconds | Reference in prompt | Headline | Opening |
|---|---|---|---|---|
| No theme (brand) | 34.6 | n/a | Fix the Zone Map Before the First Trip | First-time riders abandon their journey because the ticket machine and station signage hide the zone information they need to buy a ticket, so the age |
| Carnival | 26.1 | yes | First-Time Riders Give Up at the Ticket Machine (was ~~First-Time Riders~~) | First-time riders give up before their first trip because the ticket machine hides the zone map and the app hides the entrance, so the agency should s |
| Almanac | 29.5 | yes | First-Time Riders Give Up at the Ticket Machine | First-time riders abandon their first trip because the ticket machine, the station map, and the app each fail to tell them which zone to buy and which |
| Brutal | 25.2 | yes | First-time riders give up at the ticket machine, before the first trip (was ~~First-Trip Failure~~) | The agency must fix zone clarity and station entry guidance before any other change, because those two failures stop first-time riders before their fi |

## journey

| Theme | Seconds | Reference in prompt | Headline | Opening |
|---|---|---|---|---|
| No theme (brand) | 25.3 | n/a | First time riders fail at ticket machines | first phase "Planning the route", the rider feels confident: "I have the app and I know where I am going." |
| Carnival | 31.5 | yes | The machine beats the rider before the first trip. | first phase "Planning the route", the rider feels confident: "I have the app and I know where I am going." |
| Almanac | 27.1 | yes | The ticket machine defeats the first-time rider | first phase "Planning the route", the rider feels confident: "I have the app and I know where I am going." |
| Brutal | 31.7 | yes | The ticket machine defeats the first-time rider | first phase "Planning the route", the rider feels confused: "I need to know where to go and what to buy." |

## prd

| Theme | Seconds | Reference in prompt | Headline | Opening |
|---|---|---|---|---|
| No theme (brand) | 163.0 | n/a | The ticket machine is where first-time riders give up | The agency should resequence the ticket machine to ask destination before zone and move the zone map to the point of sale, because every rider who str |
| Carnival | 210.3 | yes | The ticket machine asks for a zone before a destination | Riders who cannot resolve the zone question at the machine do not come back, and the fix is the machine's first question and the map's position, not a |
| Almanac | 201.8 | yes | The ticket machine is where first-time riders give up | The agency should reverse the machine's question order and move the zone map to the point of purchase; the rider's failure is a sequencing problem, no |
| Brutal | 169.7 | yes | First-time riders quit at the machine, not the platform | The agency should reorder the ticket machine to ask destination before zone and move the zone map to the ticket window, before any other change to the |

## personas

| Theme | Seconds | Reference in prompt | Headline | Opening |
|---|---|---|---|---|
| No theme (brand) | 34.2 | n/a | First-time riders fail at the ticket machine, not the train | The primary variable separating these riders is their ability to translate abstract zone maps into a specific ticket purchase before reaching the plat |
| Carnival | 29.5 | yes | The machine asks for zones before destinations. | Riders split by whether they trust the map or the machine, and by whether they seek staff or self-serve. |
| Almanac | 30.4 | yes | First-time riders fail at the ticket machine, not the train. | The set separates riders by where they lose confidence: the zone map, the platform number, or the machine's order of questions. |
| Brutal | 29.3 | yes | Riders fail at the machine, not the train | The split is between those who trust the map and those who trust the machine, and those who ask staff and those who do not. |

## quiz

| Theme | Seconds | Reference in prompt | Headline | Opening |
|---|---|---|---|---|
| No theme (brand) | 104.7 | n/a | Identify the main barriers for new transit riders | First-time riders face confusion over ticket zones and platform locations. Staff and riders report that ticket machines and signage create unnecessary |
| Carnival | 124.4 | yes | Diagnose first trip failures and pick the first fix | First time riders stall at the ticket machine and get lost on the concourse. The zone map hangs too far away and the platform numbers disagree. |
| Almanac | 92.9 | yes | Diagnose first-week rider friction points | First-time riders fail at the ticket machine and wayfinding before reaching the platform. Staff logs and rider interviews identify the specific sequen |
| Brutal | 122.3 | yes | Diagnose first trip failure points | First-time riders fail at the ticket machine and wayfinding before they reach the platform. Staff logs and rider interviews identify the specific fric |

## prototype

| Theme | Seconds | Reference in prompt | Headline | Opening |
|---|---|---|---|---|
| No theme (brand) | 47.8 | n/a | First Ride | A guided companion that turns a new rider's anxiety into a clear, step-by-step plan for their first trip. |
| Carnival | 33.1 | yes | First Trip | A 3-step helper that turns a new rider's origin, destination, and time into a single ticket, a route, and a 30-second prep list. |
| Almanac | 60.6 | yes | First Trip (was ~~First Trip Almanac~~) | A single-page helper that walks a new rider through the exact steps of their first journey, from ticket purchase to platform, using their specific rou |
| Brutal | 43.3 | yes | First Trip | A single-screen helper that turns a rider's origin, destination, and time into a plain-language ticket plan and a step-by-step station guide. |
