---
title: What I Learned Building a Scaling Detection System
date: 2026-12-29
description: How we used pressure and flow measurements to detect worsening scaling in heat exchangers, then explored which operating conditions were associated with it.
tags: [Machine Learning, Time Series, Industrial AI, Oil and Gas, Feature Engineering, SHAP]
draft: false
---

I was going over some old papers I found while cleaning out my office for the new year and found some sketch notes about a project I developed a few years ago which still has a nice place in my heart until this day. It was one of the coolest projects I worked on while at that company at the time, so I decided to share some of the lessons I learned while building a scaling detection system for heat exchangers in oil and gas operations.

A heat exchanger transfers heat between two fluids through a wall. In oil and gas operations, those fluids often contain sediment, heavy hydrocarbons and minerals that can build up on that wall. We call this buildup *fouling*. When dissolved minerals come out of solution and form a deposit, we call it *scaling*.

The deposits make it harder for heat to pass through the wall. Imagine when you're using a water rose and you press your finger on the tip of it. You block the flow, and the pressure builds up: water goes out like crazy. Inside a tube, they also leave less room for the fluid to flow, like your finger on the rose. To push the same amount of fluid through a narrower passage, you generally need a larger pressure difference between the inlet and the outlet. That's the pressure drop (ΔP) we measured.

{{< figure src="figures/tubes.svg" alt="Cross sections of two tubes with the same outer diameter. Deposits narrow the passage in the second tube." caption="A layer of deposits can affect both heat transfer and flow. We used the change in flow resistance to look for signs of scaling." >}}

By the time an exchanger needs chemical cleaning, the team may have to take it out of service. Usually this leads to some kind of downtime, which costs a lot on industrial operations. While leading the project, we wanted to give operators an earlier indication that scaling was getting worse and help them investigate what was happening in the process at the time pointing to the correct conditions.

We started with a simple limit. If the measured pressure drop exceeded the design value by a certain margin, we'd raise an alarm. The trouble was that an exchanger could stay above that limit for weeks. Scaling is a condition that rarely improves on its own, so even if the operator managed to stabilize the process, the deposits were still there. The next morning, the operator would see the same alarm. This would lead to two possibilities:

- either we would have a low threshold alarm, with no more information on the condition of the equipment, creating a permanent alarm that would be difficult to manage, or
- we would have a high threshold alarm, which would be too late to take any action.

We ended up tackling the problem in two stages. First, we used the exchanger's design curve and a pair of moving averages to identify periods of worsening. Then we trained a classifier to see which operating conditions and chemical treatments were associated with those periods. The turning point of this project was this idea that I had to switch the goal from "detecting scaling" to "detecting worsening scaling". That distinction made it easier to give operators a useful signal during each alarm.

I used synthetic data to recreate a plot I used on the project. Look at the points around 100% of design flow. In some periods, the pressure drop was close to what we expected. In others, it was more than twice as high. How could we tell when things started getting worse?

{{< figure src="figures/operation.svg" alt="Blue points cluster well above the design curve. At similar flow rates, later green and yellow points lie close to the curve." caption="Each dot is a simulated reading. Color runs from purple for the earliest period to yellow for the latest. Both axes show percentages of their respective design values. The dashed lines mark a ±10% margin around the curve." >}}

I've left out equipment identifiers, plant tags and dates. I rebuilt the example we'll discuss here with synthetic data. All the scores and feature rankings below come from that simulation.

## 1. High or getting worse?

Even a clean exchanger will usually show a higher ΔP when you push more fluid through it. And the relationship isn't linear. The first thing I wanted to know about any pressure reading was how much fluid was flowing at the time.

The equipment curve gave us a reference pressure drop for each flow rate. We allowed some room on either side of that curve for normal variation, sensor noise and the fact that the curve itself was an approximation. We called that range the *admissibility band*.

{{< figure src="figures/curve.svg" alt="At design flow the expected pressure drop is 40 units. The upper limit is 44 and the measured value is 50." caption="The small dots show the first nine days. The band spans ±10% of the design curve. On day 10, the line from 40 to 44 covers the tolerance. The remaining 6 units, from 44 to 50, exceed it." >}}

Once we started following the gap between the measurement and the curve over time, we could distinguish three situations.

- **Rising within the band.** It could be an early deposit, a temporary change in the process or just sensor noise. We let it pass.
- **Rising above the band.** If the excess kept growing, we wanted the operator to know.
- **Steady above the band.** The exchanger might still need cleaning. Another alarm would tell the operator very little about what had changed since yesterday.

We still cared about the absolute pressure drop for maintenance planning. For this alarm, I wanted to spot a sustained rise in the excess.

## 2. Quantifying degradation over time

Let's follow day 10 through the detector. We measured a pressure drop of 50. How much of that would we expect from the flow alone?

I use \(t\) for the day and \(Q(t)\) for the flow we measured that day. The design curve gives us a reference point. At the design flow \(Q_d\), the expected drop is \(\Delta P_d\). For the synthetic example, I used a power law to get the expected drop at any other flow.

$$
\Delta P_{\mathrm{th}}(t) = \Delta P_d \left(\frac{Q(t)}{Q_d}\right)^n
$$

For the simulation I chose \(\Delta P_d = 40\) and \(n = 1.8\). At 90% of design flow, the expected drop is about 33. On day 10 we're at design flow, so the ratio is 1 and the curve gives us 40.

Repeating that calculation for each day gives us a second pressure trace. In the first few days below, both lines rise and fall together as the flow changes. Later, the measured pressure drop starts to pull away from the theoretical one.

{{< figure src="figures/delta.svg" alt="Measured and theoretical pressure drops initially move together. At design flow on day 10, the measured drop is 50 and the theoretical drop is 40, a gap of 10 units." caption="The same operating point as in the design curve above, now shown on day 10. The vertical gap is the full difference before applying any tolerance." >}}

The vertical gap is the **residual** \(r\). It's how far the measured drop \(\Delta P_m\) sits above or below the theoretical drop \(\Delta P_{\mathrm{th}}\) at that day's flow.

$$
r(t) = \Delta P_m(t) - \Delta P_{\mathrm{th}}(t)
$$

$$
r(10) = 50 - 40 = 10
$$

### Why multiply by K?

Suppose I see the same gap of 10 on a day when the flow is much lower. Should those two readings carry the same weight in a moving average?

We used a **flow correction factor** \(K\) to put each gap on the same reference scale. We divided the design flow by the measured flow and squared the result. This requires a positive flow.

$$
K(t) = \left(\frac{Q_d}{Q(t)}\right)^2
$$

$$
r_N(t) = K(t)\,r(t)
$$

On day 10, \(K = 1\), so the normalized residual \(r_N\) is still 10. At half the design flow, \(K = 2^2 = 4\) and that same gap would count as 40. We got the same result by multiplying both pressure drops by \(K\) before subtracting them.

The two exponents do different jobs. The 1.8 describes the synthetic design curve. The square in \(K\) is the approximation we used to compare readings across flows.

### How much reaches the detector?

We allowed a 10% margin in this example. On day 10 that's 4 units on top of the expected 40. Of the 50 we measured, only 6 sit above the upper limit of 44.

I call the normalized **excess above the limit** \(E\). I subtract the margin from the residual and multiply what's left by \(K\). The \(\max\) just replaces any negative remainder with zero.

$$
E(t) = K(t)\max\left(0, r(t) - 0.10\,\Delta P_{\mathrm{th}}(t)\right)
$$

Here's the whole calculation for day 10, with \(K = 1\).

$$
E(10) = 1 \times (10 - 0.10 \times 40) = 6
$$

A measured drop of 43 at the same flow would give us a residual of 3 and a detector input of zero. That's why the detector can't see a gradual rise that stays inside the band.

Now repeat the calculation for all ten points on the design curve, this time in chronological order. The first six days have positive residuals, but none exceed the margin. On day 7, the residual of 4 just clears it. After normalization, only 0.15 units make it through.

{{< figure src="figures/bridge.svg" alt="Daily residuals become six zeros followed by 0.15, 2.48, 4.15 and 6. The last three and seven days form the two averaging windows." caption="Each column is one day. Both averages use the bottom row, including the zeros. Values are rounded for display." >}}

## 3. Detecting a worsening trend

We wanted a rule an engineer could check against the pressure history. Take the bottom row of the last figure. How does the average of the last three days compare with the average of the last seven?

I call the difference the **trend signal** \(S\). When \(E\) climbs, the short average pulls ahead. If \(E\) stays at 6 for a week, both averages settle at 6 and \(S\) falls back to zero. That's exactly the case that used to leave our first alarm on for weeks.

$$
S(t) = \mathrm{MA}_3(E)_t - \mathrm{MA}_7(E)_t
$$

On day 10, the three-day moving average uses 2.48, 4.15 and 6. It comes to about 4.21. The seven-day average still includes three zeros and comes to about 1.83.

$$
S(10) \approx 4.21 - 1.83 = 2.38
$$

I chose a threshold of 1.5 for the simulation. On day 9, \(S\) was 1.29. Today it crossed the threshold. That's one flagged day, still too early to tell whether the rise will last. In the field, we tuned the thresholds by hand using each exchanger's history and operating conditions.

To show what happens next, I simulated a longer, noisier series of \(E\) directly. I applied the same threshold, joined runs separated by a single quiet day and discarded isolated points. Here's a stretch of that separate simulation.

{{< figure src="figures/window.svg" alt="The three-day average pulls ahead of the seven-day average. Their difference crosses 1.5 on day 838 and briefly dips below it on day 841." caption="The upper plot shows the excess and its two moving averages. The shaded windows cover days 838–842 and 846–848. The one-day dip on day 841 stays in the first window." >}}

There's a small timing detail here that matters later when we train a model. Looking back, I can mark day 838 as the start of the first window. On day 838 itself, I still don't know whether it's an isolated point. I need the second reading on day 839 to confirm it.

We tried three pairs of windows. On the same 2,000 simulated days, the **3- and 7-day** averages picked up 159 candidate windows. The **7- and 14-day** pair gave us 85, and the **14- and 21-day** pair gave us 52. The shorter pair responded quickly to abrupt changes. The longer pairs smoothed out more of the day-to-day variation, at the cost of a delay on some of the steeper climbs.

### When one event produces several alarms

By *event*, I mean a period when we suspect scaling is getting worse. A single event can produce several candidate windows as the flow fluctuates and the signal moves back and forth across the threshold. An *alarm* is the notification we decide to send to the operator. We didn't want every window to become one.

Our first filter remembered the highest excess pressure drop reached during an alarm window. We'd allow another alarm if the new peak exceeded that record minus a small tolerance. That cut down on repeat alarms during a climb.

When I looked at a longer stretch of history, I found that we'd also filtered out years of new alarms. A particularly severe episode had set a record. Even after the exchanger was cleaned, every subsequent climb was being compared with that old peak. I'd managed to build a filter that could silence every new alarm. 🤦🏻

{{< figure src="figures/history.svg" alt="The simulated signal peaks on day 818. The peak filter stops passing alarms, while a filter with a reset picks up later climbs." caption="Each tick marks the start of a window retained in the backtest. The three rows use the same pressure history." >}}

In this simulation, the peak on day 818 reaches 123.6 units. From day 820 onward, the detector finds 88 candidate windows. The filter keeps none of them.

We gave the filter a way to forget the old peak. We could reset it at zero, but in the field the pressure drop rarely came all the way back into tolerance. In the simulation, resetting at 15 units brings back 78 of those 88 windows. Set the reset too high, though, and a brief dip can bring back repeat alarms too. I went through those windows with the operators before settling on the settings.

## 4. Linking process variables to worsening events

Keeping the detector separate from the XGBoost classifier worked well in the real world. The detector told operators when to look. The classifier helped them narrow down which operating conditions to investigate.

That separation also gave us a way to evaluate the product. Were we calling the operator at the right time? When we did, did we help them decide where to look? We could change the classifier without changing what an alarm meant.

### From more than 50 sensors to eight inputs

We started with readings from more than 50 sensors. We cleaned the readings, aligned their timestamps, aggregated them over common intervals and worked with process engineers to turn them into quantities we could use. By the time we got to the classifier we had eight or nine inputs. The pressure calculation we just walked through gives you an idea of how much work could go into a single one.

I used eight inputs for the simulation. The names below belong only to this example.

- **Equipment condition.** `feature_a` is yesterday's normalized excess pressure drop, \(E(t-1)\).
- **Process conditions.** `process_a` through `process_d` track different aspects of the operating regime. They fluctuate together to some extent, each with its own noise and response time.
- **Treatment and stability.** `chemical_a` and `chemical_b` represent two treatment levels. `feature_b` tracks process stability.

To give the model something to learn, I simulated the operating conditions first. I added a delayed response to the pressure series from Section 3. For instance, a temporary dip in `chemical_a` tends to raise the excess over the next few days. The second treatment responds to changes in stability. Only then did I run the detector to generate the labels.

To give operators some lead time, I'd first decide when they need the forecast.

### What could we have known yesterday?

Think back to day 10. I used that day's pressure reading to calculate \(S = 2.38\). If I ask XGBoost to predict the crossing the night before and give it day 10's pressure, I've handed it part of the answer. That's *proxy leakage*.

I'd still keep yesterday's pressure. It tells us something about the condition of the exchanger, and there can be a physical feedback loop. Under some operating conditions, changes in pressure can affect whether more minerals precipitate. That's a reason to look at the history, even if we can't tell from the pressure alone what's happening inside the tube.

I'd choose between two targets depending on the decision at hand.

1. **Will the alarm be active today?** I'd train an XGBoost classifier using data available through day \(t-1\). A climb can start before we have enough evidence to confirm it.
2. **How much will the residual change over the next week?** I'd use regression to predict \(r_N(t+7)-r_N(t)\). Here I can use today's reading because it sets the starting point for the forecast.

{{< figure src="figures/forecast.svg" alt="An alarm forecast uses the previous 14 days through yesterday. A seven-day residual forecast starts today and measures change through day seven." caption="The last reading I can use depends on when the forecast is made. Both examples use the same pressure history." >}}

I tested the daily alarm forecast. The figure shows how far back we could look. For this run I only took yesterday's eight values. Of the 2,000 simulated days, that leaves 1,999 days with both inputs and a label.

I labeled a day positive if \(S\) was above 1.5, the window was already confirmed and the peak so far had cleared the filter with a reset at 15. As in the day 838 example, the first crossing gets a zero. I can't go back and change it once I've seen the next day.

### What the risk score means

I set aside the last 400 days before training. For each of those days, `model.predict_proba(X)[:, 1]` gives the score for an active alarm using only readings through the previous day. I used the same threshold we used in production, 0.5. The first score above it marks a detection. Consecutive days above it form one alarm.

{{< figure src="figures/risk.svg" alt="The score exceeds 0.5 for seven consecutive days, from day 1667 through day 1673." caption="The longest predicted alarm in the test period. The line marks the first detection and the shaded area spans all seven positive predictions." >}}

On day 1,667 the score jumped from 0.097 to 0.609. For seven days the model and the detector agreed. On day 1,674 the score fell to 0.225 while the detector still had the alarm on.

That's the distinction I'd want an operator to see. The score estimates whether the detector will flag the day. To interpret it as a probability, I'd first check calibration on unseen data. Even then, the model can't tell us how much scale is inside the tube.

### Testing on the next operating period

A shuffled `StratifiedKFold` split can put Monday and Wednesday in training and Tuesday in validation, all from the same climb. Keeping the proportion of alarms similar across folds does little to tell me how well the model will handle a new episode months later.

To be fair, scaling itself is often driven by where the plant sits in feature space, meaning a combination of operating conditions and chemical dosing—rather than by time directly. If the goal is simply to map that operating region, `StratifiedKFold` is a reasonable starting point. I still compare against `TimeSeriesSplit` because consecutive readings from the same episode are heavily correlated: shuffled folds mostly test interpolation inside a familiar regime, while chronological folds test whether the boundary holds up on a new one.

I compared five shuffled folds with five expanding windows using `TimeSeriesSplit`. I pooled the predictions each model made on days left out of its training fold and compared the same 1,330 days. Daily F1, which balances precision and recall, was 0.468 with shuffling and 0.420 in chronological order. I'd use the second setup to evaluate a forecast for a new operating period.

{{< figure src="figures/validation.svg" alt="Shuffled and chronological splits with daily F1 scores of 0.468 and 0.420 respectively." caption="The seven-day gap in the middle panel applies only to the weekly regression example. The bars compare the daily classifiers at a threshold of 0.5, without that gap." >}}

On the 400 test days, the detector flagged 94. XGBoost caught 47, missed the other 47 and flagged 18 extra days. That's a test F1 of 0.591. The seven-day stretch in the risk plot counts as seven true positives here. An operator would have seen one alarm.

The gap in the middle panel is easy to miss. If validation starts on day 21, the target for day 14 already uses the reading from day 21. I'd stop training at day 13 and leave days 14 through 20 out of the training examples. With one row per calendar day, that's `gap=7`. For irregular readings, I'd check the actual dates when each outcome becomes known.

### Using SHAP to decide what to inspect

When we filtered out repeat alarms in the original project, the SHAP ranking changed. One pattern caught my eye in both models. At higher concentrations, one of the chemical treatments consistently pushed the prediction toward a lower risk of alarm. That made sense to the team given how we used it to slow mineral buildup.

I wanted to show how to read that kind of result without sharing plant data. I trained two models on the synthetic data, keeping the dates and inputs fixed. One learned to predict every confirmed crossing. The other learned to predict only the ones that passed the peak filter.

The top half of the plot shows how much each input moved the predictions on average, in either direction. To see which way the prediction moved, I kept the sign of the SHAP values in the bottom half.

{{< figure src="figures/shap.svg" alt="The share of chemical_a rises from 38.9% to 43.4% after filtering. Its mean signed contribution drops from +1.25 at the lowest levels to −0.86 at the highest." caption="TreeSHAP on 400 synthetic test days. Top bars show each input’s share of total mean absolute SHAP. Below, I sorted the same days by the previous day’s chemical_a level and split them into four equal groups." >}}

In the simulation, `chemical_a` accounted for 38.9% of the total before filtering and 43.4% after. In the filtered model its average contribution went from +1.25 in the lowest group to −0.86 in the highest. Those are changes in the model's log odds, so you can't read them as percentage points of risk.

I built that relationship into the simulation. Recovering it tells me the model picked up the pattern. It doesn't tell me what would happen if an operator changed a dose.

That's where I'd sit down with a process engineer and put the treatment and pressure histories on the same time axis. Did the dose change before the pressure started climbing, or did someone adjust it because they'd already noticed the climb? SHAP helped me decide which traces to pull up first.

## 5. What I'd do next

The project performed well against the human-labeled history, both in catching worsening events and in surfacing the operating conditions behind them. Because scaling is a slow process that unfolds over months, catching an episode over a seven-day window is plenty of time for an operator to react, especially once a stuck alarm has been replaced by focused alerts and an explainable Stage 2 model. In practice, operators never saw seven separate alerts anyway, since the consecutive days above threshold were aggregated into a single active alarm that cleared only once the risk dropped. The daily F1 in the simulation above is just a convenient proxy for comparing splits offline.

I delivered this project in around 3 months of work, and I would love to have done even more. If I picked up the project again, I'd start with three experiments.

1. Compare the moving averages with an exponentially weighted moving average (EWMA) and a cumulative sum chart (CUSUM). I'd look at how early each catches a slow climb and how many repeat alarms an operator gets along the way.
2. Build one to seven days of lags, rolling statistics and absolute and percentage changes using only data available at the prediction cutoff.
3. Compare the lagged XGBoost model with a sequence model using a week of readings. For the separate regression task, I'd check whether the model beats a simple forecast that the residual will stay where it is today.

I'd use expanding training windows for each comparison and review the results one episode at a time. If a model caught ten windows during one long climb and missed the next climb entirely, I'd want that to be obvious in the evaluation.

### Reproducing the example

Save [reproduce.py](reproduce.py), [model.py](model.py) and [requirements.txt](requirements.txt) together. I used Python 3.11 in a virtual environment. On macOS, XGBoost also needs OpenMP (`brew install libomp`).

```sh
python -m pip install -r requirements.txt
python -B reproduce.py
python -B model.py
```

The first script generates the pressure series and detector plots. The second trains XGBoost, prints the scores and writes the three model charts to `figures/` in English and `figures-pt/` in Portuguese. The site serves static SVGs.
