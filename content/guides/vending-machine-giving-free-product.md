---
title: Why Is My Vending Machine Giving Away Free Product?
slug: vending-machine-giving-free-product
section: equipment
category: Operator questions
label: Researched guide
tag: Repairs
layer: library
draft: false
updated: '2026-12-06'
summary: Free vends and double vends usually trace to a drop sensor, a motor that isn't stopping at home, or a controller that's lost its settings.
description: 'Vending machine giving free vends or double vending? Usual causes: a dirty or blocked drop sensor, a motor home switch, or the controller. How to diagnose each.'
gap_type: Thin
word_count: 757
sources:
- title: 'r/vending: Free vends. Delivery door blocking sensor'
  url: https://www.reddit.com/r/vending/comments/1elhe6e/free_vends_delivery_door_blocking_sensor/
  type: forum
- title: 'r/vending: AMS 39VCB free item?'
  url: https://www.reddit.com/r/vending/comments/1fnp51g/ams_39vcb_free_item/
  type: forum
- title: 'r/vending: Unlimited double vending and return of cash problem'
  url: https://www.reddit.com/r/vending/comments/1dj5pk3/unlimited_double_vending_and_return_of_cash/
  type: forum
- title: 'r/vending: First machine giving away drinks and changing prices'
  url: https://www.reddit.com/r/vending/comments/1vqd4p7/first_machine_2_months_in_and_its_giving_away/
  type: forum
- title: 'r/vending: Free vend problem'
  url: https://www.reddit.com/r/vending/comments/17f7c8d/free_vend_problem/
  type: forum
- title: 'VENDiscuss: USI CB500 giving away free product'
  url: https://vendiscuss.net/topic/35724-usi-cb500-giving-away-free-product/
  type: forum
- title: 'VENDiscuss: DN5591 sold out'
  url: https://vendiscuss.net/topic/36975-dn5591-sold-out/
  type: forum
- title: Wittern/USI GVC2 controller programming manual (drop sensor sensitivity)
  url: https://www.vendingconcepts.com/wp-content/uploads/2023/04/wittern-usi-model-3500-series-gvc2-controller-programming-manual-4215507-rev-e.pdf
  type: authority
- title: 'Fast Vending Machines: Troubleshooting drop sensors and guaranteed delivery'
  url: https://fastvendingmachines.com/blog/vending-drop-sensors-guaranteed-delivery/
  type: authority
faq:
- q: What is a drop sensor on a vending machine?
  a: An infrared beam across the delivery area that confirms an item actually fell. If it doesn't see one, the machine can retry, offer another selection or refund.
- q: Why does my vending machine vend two items?
  a: Usually a spiral motor that isn't stopping at its home position, or a product that's loaded too loosely in the spiral. Swap motors between two columns to see whether the problem follows the motor.
- q: Can I turn off the drop sensor?
  a: Many controllers let you, but then customers who don't get their item won't get an automatic retry or refund. Operators generally fix the sensor rather than switch it off.
- q: How do I know how much product I'm losing?
  a: Count a few columns before and after a visit and compare that with paid sales from your reader and cash reports. A [service log](/tools/restock-and-service-log/) makes the pattern obvious.
related_articles:
- never-let-it-run-empty
- a-terrible-day-in-vending
related_tools:
- restock-and-service-log
source_note: Forum points summarize operator experience on r/vending, r/vendingmachines and VENDiscuss, in our own words. They're operator reports, not verified facts. Check your machine's manual and current local rules.
---
**Short answer:** When a machine hands out free product, it usually believes the first vend failed. The most common cause is the drop sensor (the "guaranteed vend" beam across the delivery area). If it's dirty, misaligned, blocked or failing, the machine thinks nothing fell and lets the customer pick again or returns the money. The next most common causes are a spiral motor that doesn't stop at its home position, which gives double vends, and a controller with unstable power or corrupted settings.

Operators post this one constantly, usually after noticing that inventory drops faster than sales. Here's how they track it down.

## First, confirm it's really free vends

Compare what left the machine with what you were paid for. Count one or two columns before and after a service visit, and check your card reader and cash reports. If the counts don't match:

- **One column is losing product:** suspect that column's motor or spiral.
- **Product is gone across the machine:** suspect the drop sensor or the controller.
- **Cash is coming back out:** look at the coin mechanism and bill validator settings and at the sensor's refund behavior.

## Cause 1: The drop sensor

Most modern snack and combo machines use an infrared beam across the bottom of the product area. When an item falls through it, the machine counts the vend. If the item doesn't break the beam, many machines are set to try again, offer another selection, or refund.

What operators check:

- **Dirt and residue.** Dust, sticky soda and crumbs on the emitter and receiver strips. Clean them gently with a dry or barely damp cloth, following the manual.
- **Something in the beam.** In one r/vending thread the delivery door flap was blocking the sensor. Look for a bent flap, a stuck item or a loose panel.
- **Alignment and wiring.** A strip knocked loose during a move, or a harness that's unplugged or wet.
- **Sensitivity.** Some controllers have a drop-sensor sensitivity setting. The programming manual for one common controller, the Wittern/USI GVC2, describes it, and operators adjust it when the sensor misses light items. Use your machine's own manual for the menu path and values.

Most controllers have a sensor test in the service menu. Run it and pass your hand or an item through the beam to see whether it registers.

## Cause 2: A motor that doesn't stop at home

Each spiral motor has a switch that tells the controller when the spiral has made one full turn. If that switch is sticking or the motor is wired wrong, the spiral can turn too far and drop two items, or keep turning. Operators report fixing double vends by swapping the motor with a neighbor's to see if the problem moves with it, then replacing the bad motor.

## Cause 3: The controller or power

One new operator described a combo machine that was giving away drinks and changing prices on its own. Responders pointed to unstable power or a failing control board. When prices, settings or the display change by themselves, operators say to stop guessing:

- Take the machine out of service, or disable the affected selections.
- Check the outlet and the power supply. The equipment library covers [power and outlet requirements](/guides/power-gfci-and-outlets/).
- Reset to defaults and reprogram from the manual, or have a tech test the board.

## Cause 4: Customers gaming it

Shaking, tilting and fishing for product all happen, and drop sensors exist partly to discourage them. If losses line up with one shift or one spot, talk to the host. Never encourage anyone to rock a machine. Vending machines can tip over and seriously injure people.

## FAQ

**What is a drop sensor on a vending machine?**
An infrared beam across the delivery area that confirms an item actually fell. If it doesn't see one, the machine can retry, offer another selection or refund.

**Why does my vending machine vend two items?**
Usually a spiral motor that isn't stopping at its home position, or a product that's loaded too loosely in the spiral. Swap motors between two columns to see whether the problem follows the motor.

**Can I turn off the drop sensor?**
Many controllers let you, but then customers who don't get their item won't get an automatic retry or refund. Operators generally fix the sensor rather than switch it off.

**How do I know how much product I'm losing?**
Count a few columns before and after a visit and compare that with paid sales from your reader and cash reports. A [service log](/tools/restock-and-service-log/) makes the pattern obvious.
