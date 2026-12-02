# Ask-the-data evaluation

|   # | question                                                                | new_filters                                                                                 |   new_removed_ids | new     |   new_ungrounded |
|----:|:------------------------------------------------------------------------|:--------------------------------------------------------------------------------------------|------------------:|:--------|-----------------:|
|   1 | What are the most common problems when something goes wrong?            | something went wrong = yes                                                                  |                 0 | correct |                  |
|   2 | Which opportunity ranks first and what is its score?                    | none (all posts)                                                                            |                 0 | partly  |               20 |
|   3 | What is the status of hypothesis H1?                                    | none (all posts)                                                                            |                 0 | correct |                  |
|   4 | Is H8 supported, that most non-returners had nothing go wrong?          | none (all posts)                                                                            |                 0 | correct |                  |
|   5 | What share of Play Store reviews were 1-star in April vs November 2026? | 1-star only; source playstore; months 4,11                                                  |                 0 | correct |                  |
|   6 | In which category is rebooking a preferred professional strongest?      | themes T05 can't rebook preferred pro, T19 loyal to a pro (positive), T22 app or booking UX |                 0 | correct |                  |
|   7 | How many posts are there from each source?                              | none (all posts)                                                                            |                 0 | correct |                  |
|   8 | What do happy customers praise?                                         | something went wrong = no                                                                   |                 0 | correct |                  |
|   9 | What do people complain about with AC service?                          | category ac_service_repair; something went wrong = yes                                      |                 0 | correct |                  |
|  10 | Which cities have the most complaints?                                  | something went wrong = yes                                                                  |                 0 | partly  |            1,129 |
|  11 | How many posts mention refund problems?                                 | themes T16 refund problem; something went wrong = yes                                       |                 0 | correct |                  |
|  12 | Why do customers say they won't use Urban Company again?                | repeat signal = will not use again                                                          |                 0 | correct |                  |

## 1. What are the most common problems when something goes wrong? [new: correct]
model: openai/gpt-oss-20b; facts hit 4/4; ungrounded numbers: none

The most frequent “something went wrong” complaints revolve around professional quality, cancellations, and support issues.

- **Professional quality problems** – 16.7 % of posts (186/1155) cite technicians who misdiagnose, bill incorrectly, or damage equipment.  
- **Cancellations or rescheduling** – 13.9 % (141/1155) report last‑minute cancellations or wrong‑time bookings.  
- **Unreachable support** – 11.5 % (112/1155) complain that customer service is unresponsive or unhelpful.  
- **Late or no‑show professionals** – 9.5 % (101/1155) note that the pro arrives late or not at all.  
- **Extra or hidden charges** – 9.0 % (99/1155) flag unexpected fees or price hikes.  
- **App/booking UX glitches** – 8.6 % (139/1155) mention app crashes, OTP failures, or booking delays.  

These themes are also the most common when any of the up to three themes are mentioned: support unreachable (31.2 %), professional quality (21.8 %), cancellation/reschedule (21.6 %), extra charges (14.3 %), late/no‑show (14.2 %), and app UX (13.8 %).  

*Quotes supporting key points:*  
- “unprofessional technicians will get assigned and wrongly bill us…” [ps_03ecb34153a6ffe0]  
- “Their service partner reached the wrong location and refused to come…” [ps_3bf2dd94cc68e023]  
- “no proper customer support , app taking wrong location” [ps_076887294f46743d]  
- “the app goes blank the otp doesnt come” [ps_8ebc90cd4e61413c]  
- “partners following wrong practices to extend the bill” [ps_76d5a486eff5ddaf]

## 2. Which opportunity ranks first and what is its score? [new: partly]
model: openai/gpt-oss-20b; facts hit 2/2; ungrounded numbers: ['20']

The top‑ranked opportunity is **“Reach a human and get refunds resolved.”**  
It has a score of **19 out of 20**.  

- Rank 1 in the pre‑computed opportunity list.  
- Score 19, highest among all opportunities.  
- 353 posts mention it, representing 26.93 % of all posts.  
- This opportunity addresses the “something went wrong” category, which is the most common issue (72.5 % of posts).  
- The high score reflects its importance to users seeking resolution and refunds.

## 3. What is the status of hypothesis H1? [new: correct]
model: openai/gpt-oss-20b; facts hit 1/1; ungrounded numbers: none

**Status of H1:** The hypothesis that “Customers don’t know UC offers the service” is considered **weak** based on the available evidence.

- 25 posts support H1, but the evidence is not strong enough to confirm the claim.  
- No additional quantitative data (e.g., share of posts) is provided to strengthen it.  
- The scorecard explicitly labels H1 as “weak.”  
- No quotes directly confirm or refute the hypothesis beyond the supporting post count.  

Thus, the current assessment is that H1 remains weak and not strongly supported by the dataset.

## 4. Is H8 supported, that most non-returners had nothing go wrong? [new: correct]
model: qwen/qwen3.8-27b; facts hit 2/2; ungrounded numbers: none

No, H8 is not supported; the data indicates that most non-returners reported a problem rather than having nothing go wrong.

*   The pre-computed scorecard explicitly marks H8 as "not supported," noting that 0 of the 324 posts with a "will not use again" signal had nothing go wrong.
*   Overall, 72.5% of all posts (1,155) indicate that "something went wrong," while only 26.9% (657) indicate that nothing went wrong.
*   The most common main themes among all posts are satisfaction (20.8%), professional quality issues (12.1%), and cancellations (10.1%), suggesting that negative experiences are a significant driver of feedback.
*   Quotes from users who explicitly state they will not use the service again or are uninstalling the app consistently cite specific failures, such as unreachable support [ps_6fe14c30ebc15402], hidden charges [ps_76d5a486eff5ddaf], or poor service quality [ps_50c265a9796dc110].
*   While 20.8% of posts have "satisfied, no further need" as their main theme, this group does not constitute the majority of the dataset, nor does it align with the specific "non-returner" cohort defined in the hypothesis scorecard.

## 5. What share of Play Store reviews were 1-star in April vs November 2026? [new: correct]
model: qwen/qwen3.8-27b; facts hit 2/2; ungrounded numbers: none

The 1-star share of Play Store reviews was 43.8% in April 2026, compared to 31.6% in November 2026. This indicates a significantly higher proportion of negative feedback in April.

*   April 2026 had 2,064 total reviews with a 1-star share of 0.438.
*   November 2026 had 1,440 total reviews with a 1-star share of 0.316.
*   The 1-star share in April was approximately 12.2 percentage points higher than in November.
*   Common themes in the 1-star dataset include cancellation/reschedule (16.0% main theme) and professional quality issues (12.9% main theme).
*   Specific complaints in April included booking UX issues [ps_7df8540cd1c226af] and support unreachability [ps_094fc93749429b88], while November complaints focused on cancellations [ps_d8f0ba02ed5e6549] and professional quality [ps_871d91f509240d5a].

## 6. In which category is rebooking a preferred professional strongest? [new: correct]
model: qwen/qwen3.8-27b; facts hit 1/1; ungrounded numbers: none

Rebooking a preferred professional is strongest in the **womens_salon_spa** category, where it accounts for 21% of posts with a 4.8x lift.

*   **Category Dominance:** The pre-computed table ranks "Rebook my preferred professional" as strongest in womens_salon_spa (21%, 4.8x), followed by cleaning (9%, 1.9x) and ac_service_repair (6%, 1.4x).
*   **User Frustration:** Users explicitly request features to manage their preferred list, noting the lack of options to remove or select specific professionals [ps_09e0511d443a74b9].
*   **Availability Issues:** A key pain point is that preferred professionals are often marked unavailable when slots open, preventing rebooking [ps_509338069a9b6a75].
*   **Positive Loyalty:** Despite rebooking difficulties, many users express strong loyalty to specific professionals, praising their professionalism and hygiene [ps_41d141b61de929db, ps_15ce5ff847961558].
*   **Context:** This theme is part of a broader set of 322 posts (14.6% of the dataset) where app/booking UX is the main theme for 48.0% of cases.

## 7. How many posts are there from each source? [new: correct]
model: openai/gpt-oss-20b; facts hit 3/3; ungrounded numbers: none

There are 1,833 posts in total, with the vast majority coming from the Play Store.  

- **Play Store**: 1,781 posts (97.2 %)  
- **Consumer Complaints**: 42 posts (2.3 %)  
- **App Store**: 10 posts (0.5 %)  

These figures come directly from the “source” breakdown in the STATS table. No other sources are represented in the dataset.

## 8. What do happy customers praise? [new: correct]
model: qwen/qwen3.8-27b; facts hit 2/2; ungrounded numbers: none

Happy customers primarily praise the overall service quality and express satisfaction with no further needs, while also highlighting loyalty to specific professionals and positive InstaHelp experiences.

*   **Overall Satisfaction:** The dominant theme is being satisfied with the service and having no further needs, cited as the main theme in 77.1% of posts and mentioned in 80.2% [ps_2049250d16be9649, ps_9f7eabfdc2dab41d].
*   **Professional Loyalty:** 9.4% of posts identify loyalty to a specific pro as the main theme, with users praising professionals for being polite, hardworking, and reliable [ps_341369096c53468d, ps_d6e5feb6fc724b05].
*   **InstaHelp Experience:** 6.1% of posts focus on the InstaHelp experience as the main theme, with users noting it is a good service to recommend [ps_a16fa255bbe6ceff, ps_66f0e3a2df8ce35d].
*   **App and Booking UX:** 2.5% of posts cite app or booking UX as the main theme, describing the in-app experience as great [ps_7be0f1dac688fc7a].
*   **Service Variety:** Users also praise the variety of in-home services and hassle-free experiences, such as easy booking and on-time arrival [ps_86daf5585aac0a1c, ps_9f7eabfdc2dab41d].

## 9. What do people complain about with AC service? [new: correct]
model: openai/gpt-oss-20b; facts hit 2/2; ungrounded numbers: none

People mainly complain that the AC service is **unprofessional and low‑quality**.  
- 44.4 % of the 72 posts flag a professional quality issue (T12) – e.g., “got the worst ever service” [ps_7dec29149feac400], “Unprofessional AC service person” [ps_911c69232e5b7437].  
- 14.0 % raise **trust or safety** concerns (T18) – e.g., “intentionally damaged my AC” [ps_26df7b4e2c2c84ee].  
- 10.8 % report a **late or no‑show** technician (T13) – e.g., “technician did not arrive at the promised time” [ps_39940bdd3d115315].  
- 8.7 % mention **extra or hidden charges** (T11) – e.g., “AC technician tried to upsell the services” [ps_beb625412feb65c5].  
- 5.4 % note **app or booking UX** problems (T22) – e.g., “amount was successfully deducted… but the service was not booked” [cc_0b6e4668de2e1c06].  

These themes dominate the complaints about AC service.

## 10. Which cities have the most complaints? [new: partly]
model: qwen/qwen3.8-27b; facts hit 1/1; ungrounded numbers: ['1,129']

City-level conclusions are not reliable because only 26 of the 1,155 matching posts name a specific city. Among those few, Bangalore has the most complaints with 4 posts, followed by Mumbai with 3.

*   Bangalore is the only city with more than 3 named complaints in this dataset.
*   Mumbai follows with 3 named complaints.
*   Delhi, Vijayawada, and Chennai each have 2 named complaints.
*   Aligarh, Visakhapatnam, and Kolkata each have 1 named complaint.
*   The vast majority of complaints (1,129 posts) do not specify a city, making broader geographic comparisons impossible with this data.

## 11. How many posts mention refund problems? [new: correct]
model: openai/gpt-oss-20b; facts hit 1/1; ungrounded numbers: none

All 78 posts that meet the filters mention refund problems.  

- 78 posts total with “something went wrong” = yes.  
- 78 posts also have the theme T16_refund_problem (100 % of the filtered set).  
- The main‑theme breakdown shows 28 posts where refund problem is the primary issue, but every post in the set references it.  
- Quotes such as [ps_21bcd0846c4f908b], [ps_d33db12838c4c19b], [ps_9e830c6ad333842f], [ps_b3ad2332c3f9a941], [ps_84ee1bab5b321eac], [ps_f91e74e27fa42bfd] illustrate the refund complaints.  
- No other theme or category changes this count.

## 12. Why do customers say they won't use Urban Company again? [new: correct]
model: openai/gpt-oss-20b; facts hit 2/2; ungrounded numbers: none

Customers say they won’t use Urban Company again mainly because of repeated service failures and cost‑related frustrations.  

- **Professional quality issues** are the top single‑theme reason (73 posts, 21.4 % of the 324 “won’t use again” posts) – e.g., “they will come and ruin your appliances” [ps_86c3cc9bc51ec7fb].  
- **Cancellations or rescheduling** also drive churn (47 posts, 14.5 %) – e.g., “booking was confirmed and then cancelled” [ps_288b84d3cbf0ac3c].  
- **Late or no‑show professionals** (31 posts, 9.9 %) and **extra/hidden charges** (30 posts, 9.7 %) are additional key pain points.  
- **Support unreachable** appears in 108 posts (34.7 % of theme mentions) and is a common underlying complaint.  
- The majority of these posts come from the Play Store (95.2 %) and cover a mix of categories, with “unclear” (41.5 %) and “instahelp” (13.3 %) being the most frequent.
