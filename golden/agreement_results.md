# Golden set: hand labels vs engine

Labels: `labelling_sheet_filled.csv` (20 posts, labelled by hand by the project owner without seeing the engine's tags). Target: 80% agreement.

_Rebooking was answered as Yes/No (does the post lean towards booking again?), not the 3-way scale, so it is scored as binary: engine Yes = says they use UC regularly or rebooked; everything else = No._

## Agreement

|                                     | Gemini 3.5 Flash-Lite (analysis model)   | Groq gpt-oss-120b (cross-check)   |
|:------------------------------------|:-----------------------------------------|:----------------------------------|
| posts                               | 20                                       | 13                                |
| Something went wrong                | 19/20 (95%)                              | 13/13 (100%)                      |
| Category                            | 16/20 (80%)                              | 10/13 (77%)                       |
| Main theme (exact)                  | 13/20 (65%)                              | 4/13 (31%)                        |
| Trusted professional                | 16/20 (80%)                              | 11/13 (85%)                       |
| Leans towards rebooking (yes/no)    | 11/20 (55%)                              | 8/13 (62%)                        |
| Main theme (in engine's 1-3 themes) | 16/20 (80%)                              | 4/13 (31%)                        |
| Category (excl. human 'unclear')    | 13/15 (87%)                              | 9/10 (90%)                        |
| kappa something went wrong          | 0.87                                     | 1.00                              |
| kappa trusted professional          | 0.47                                     | 0.00                              |

_Kappa: 0 = no better than chance, 1 = perfect; above 0.6 is usually read as substantial._

## Why they disagreed (counts)

| engine                                 |   engine error |   human/legend ambiguity |   normalisation |
|:---------------------------------------|---------------:|-------------------------:|----------------:|
| Gemini 3.5 Flash-Lite (analysis model) |              5 |                       12 |               8 |
| Groq gpt-oss-120b (cross-check)        |              8 |                        6 |               5 |

## Every disagreement: Gemini 3.5 Flash-Lite (analysis model) (25)

**G01** `ps_cddc7d3b0d3dd1b3`: "This is hypocrisy, what is pay later convenience fees ??? dimaag kharab ho gaya hai kya ? payment baad me Dene ka charge, legal case dalna padega . Charging for consultations feels unfair—customers shouldn't pay just to inquire about services. If no service is booked, the fee is lost, which discoura…"
- Category: human **unclear** · engine **massage** · _human/legend ambiguity_: post is about pay-later and consultation fees across services but also mentions spa bookings; 'unclear' and 'massage' are both defensible

**G03** `ps_88830494ab5e7d9b`: "The Native Lock is working fine & for security purposes it is awesome. One Biggest Disadvantage is that if the registered user & entire family out of station, if some child or anyone touches the lock the alarm starts & keeps on making sound. There should be a facility on the apps to turn the alarm o…"
- Leans towards rebooking (yes/no): human **Yes** · engine **No** · _normalisation_: labeller answered 'leans towards rebooking' from the positive tone; the codebook only counts it when stated

**G04** `ps_3dd77fe1e8c889b5`: "language preference option is missing. what do i do when my plumber doesn't speak the local language or english. he only speaks hindi. the assigned work was also not done, because i couldn't understand what he said, he couldn't understand what i responded. i won't use this app until language filter …"
- Category: human **unclear** · engine **plumbing_electrical_carpentry** · _engine error_: the post names 'my plumber', so plumbing_electrical_carpentry is supported; the labeller read the language issue as common to all services
- Main theme (exact): human **T22** · engine **T24** · _human/legend ambiguity_: missing language-preference option: app feature (T22) vs 'other' (T24); legend has no language theme

**G05** `ps_e9032c05ce62ec02`: "Soooooper work carried out to the fullest satisfaction. I guarantee for the Bathroom cleaning service of Mr.[name]. Good Job & well-done Thank you Urban Company."
- Main theme (exact): human **T19** · engine **T20** · _engine error_: post vouches for a named professional ('I guarantee for ... Mr.[name]'): T19 fits; the engine stopped at general satisfaction (T20)
- Trusted professional: human **Yes** · engine **No** · _engine error_: vouches for a particular named professional; the engine missed it
- Leans towards rebooking (yes/no): human **Yes** · engine **No** · _normalisation_: positive tone read as Yes; no rebooking stated

**G06** `ps_c36d9637c81a27ca`: "Our home painting experience was extremely positive. From color consultation to final touch-ups, everything was handled professionally. The painters were polite, careful with furniture, and delivered a beautiful finish."
- Main theme (exact): human **T19** · engine **T20** · _human/legend ambiguity_: praises 'the painters' as a team, not one professional; T19 vs T20 depends on how 'particular professional' is read
- Trusted professional: human **Yes** · engine **No** · _human/legend ambiguity_: praise is for 'the painters' in general; whether that counts as a particular professional is a legend ambiguity
- Leans towards rebooking (yes/no): human **Yes** · engine **No** · _normalisation_: positive tone read as Yes; no rebooking stated

**G07** `ps_903fe581a6219391`: "Past services have been average. No complaints though. Technicians want you to give 5* rating always and also try to promote third party services run privately by them. Today however they crossed all limits. First booking was at 1200 for AC service. Tech did not show up until 1245. I was asked resch…"
- Trusted professional: human **No** · engine **Yes** · _engine error_: the engine read 'technicians promote their own private services' as bypassing to the same pro (T04); the reviewer does not do that

**G08** `ps_9c78af6a4d5884bb`: "I had booked 4 different services. In that one was Chocolate Roll On Wax on Hands. The service given was good. The who gave the service is someone I call regularly. But the Product used was bad as it burned my skin completely. it is giving burning sensation. I gave feedback on this and they refunded…"
- Trusted professional: human **No** · engine **Yes** · _human/legend ambiguity_: 'someone I call regularly' is loyalty to a particular professional; the labeller focused on the burn and partial refund
- Leans towards rebooking (yes/no): human **No** · engine **Yes** · _human/legend ambiguity_: 'someone I call regularly' = regular use (engine loyal_repeat); the labeller judged the bad experience

**G09** `cc_e7dc546a28b42bc7`: "Warranty amc filter price increased its scam | My email id - [email] i bought native m1 water purifiers on october - 2024, that time AMC filter replacement cost was - 4500 rupees, now currenly they charging 5500 rupees, its purly scam, 2 years back they not mention that AMC price will be increased i…"
- Main theme (exact): human **T17** · engine **T11** · _human/legend ambiguity_: Native RO AMC price rise: product/after-sales (T17) vs a charge (T11); both are in the post

**G10** `ps_f406adaeba0d5212`: "I had a wonderful experience with [name] (Urban Company salon services). The beautician([name]) was highly professional, polite, and skilled. She maintained excellent hygiene and provided the service with great care and perfection. I am extremely happy and satisfied with the overall experience. High…"
- Leans towards rebooking (yes/no): human **Yes** · engine **No** · _normalisation_: positive tone read as Yes; no rebooking stated

**G12** `ps_bf7099fb6e9ea7f5`: "never use any service they came and ask for extra charge and talk rudley with us and say cancel the booking. dont use west of money. i have booked two services for car painters.. first for curtain steel pipe fixing and cloth hanging road... but he dont have proper tools and say me hum ye nahi karte …"
- Category: human **painting_revamp** · engine **plumbing_electrical_carpentry** · _human/legend ambiguity_: 'car painters' is a typo; the jobs described are curtain-pipe fixing and screws (carpentry). The labeller took 'painters' literally
- Main theme (exact): human **T12** · engine **T11** · _human/legend ambiguity_: extra charge demanded AND work refused rudely; T11 vs T12 both carry many words

**G13** `ps_7403d66d45b5d42f`: "urban co catch the most valuable area which is so called service area. Although it is wide area but the company is growing day by day with their engineers and workers. I hope it vl change the customer thinking to prefer it over other company service."
- Leans towards rebooking (yes/no): human **Yes** · engine **No** · _normalisation_: positive tone read as Yes; no rebooking stated

**G14** `ps_25b1de7cfcfdd37e`: "Good service is provided by the [name], he is very polite and gentlemen. Having good knowledge of All the AC. All the parts of AC and outer machine are cleaned properly with foam."
- Leans towards rebooking (yes/no): human **Yes** · engine **No** · _normalisation_: positive tone read as Yes; no rebooking stated

**G16** `ps_5a6c05d00506815a`: "give the option of only full hands wax as well...there is only a combo of hands and underarms in the app available which is not feasible every time"
- Something went wrong: human **Yes** · engine **No** · _human/legend ambiguity_: a feature request (wax-only option) with no failure; the legend counts that as No, the labeller noted an unmet need
- Leans towards rebooking (yes/no): human **Yes** · engine **No** · _normalisation_: feature request read as Yes; no rebooking stated

**G17** `ps_948d302a592bd09c`: "Very disappointing experience. The team left the apartment without informing me and later falsely claimed there was no electricity or water. Both were working and demonstrated in their presence. I returned after 2 hours to find the apartment unlocked and virtually untouched. Not even basic dusting o…"
- Main theme (exact): human **T12** · engine **T14** · _human/legend ambiguity_: team left without working AND a cancellation fee: poor work (T12) vs cancellation fee (T14); the engine also tagged T12

**G18** `ps_b96ec1ced3042a1d`: "Sabse ghatiya service! Inke technician ne mere AC me GALAT GAS daal di, jisse Main PCB jal gaya. Whirlpool ne ₹16,800 ka bill bataya hai. Jab complain ki toh UC ne help karne se mana kar diya aur '30-day warranty' ka jhootha bahana bana diya jabki galti Day 1 par hui thi. Inke log appliance theek na…"
- Category: human **ac_service_repair** · engine **appliance_repair** · _engine error_: AC gas refill and AC PCB damage: the legend puts AC under ac_service_repair; the engine chose appliance_repair

**G20** `ps_09e0511d443a74b9`: "please add option to remove professionals , so i can customize favourite professional to select or delete accordingly . there is no option to remove professional . Urban company please look into this, please add an option to add or remove professional agents !!! I don't want forcefully to add profes…"
- Main theme (exact): human **T22** · engine **T05** · _human/legend ambiguity_: asks for an option to choose a favourite professional: app feature (T22) vs can't rebook preferred pro (T05); the engine also tagged T22
- Leans towards rebooking (yes/no): human **Yes** · engine **No** · _normalisation_: 'I will appreciate and edit my review' read as Yes; no rebooking stated

## Every disagreement: Groq gpt-oss-120b (cross-check) (19)

**G01** `ps_cddc7d3b0d3dd1b3`: "This is hypocrisy, what is pay later convenience fees ??? dimaag kharab ho gaya hai kya ? payment baad me Dene ka charge, legal case dalna padega . Charging for consultations feels unfair—customers shouldn't pay just to inquire about services. If no service is booked, the fee is lost, which discoura…"
- Category: human **unclear** · engine **womens_salon_spa** · _human/legend ambiguity_: fees across services, mentions spa; 'unclear' vs salon both defensible
- Main theme (exact): human **T11** · engine **T10** · _human/legend ambiguity_: consultation/pay-later fee: extra charge (T11) vs price too high (T10)

**G03** `ps_88830494ab5e7d9b`: "The Native Lock is working fine & for security purposes it is awesome. One Biggest Disadvantage is that if the registered user & entire family out of station, if some child or anyone touches the lock the alarm starts & keeps on making sound. There should be a facility on the apps to turn the alarm o…"
- Main theme (exact): human **T17** · engine **T24** · _engine error_: Native Lock alarm issue is T17; the engine fell back to 'other'
- Leans towards rebooking (yes/no): human **Yes** · engine **No** · _normalisation_: tone read as Yes; not stated

**G04** `ps_3dd77fe1e8c889b5`: "language preference option is missing. what do i do when my plumber doesn't speak the local language or english. he only speaks hindi. the assigned work was also not done, because i couldn't understand what he said, he couldn't understand what i responded. i won't use this app until language filter …"
- Category: human **unclear** · engine **plumbing_electrical_carpentry** · _engine error_: post names 'my plumber'; labeller read it as common to all
- Main theme (exact): human **T22** · engine **T24** · _human/legend ambiguity_: language-preference option: T22 vs T24

**G05** `ps_e9032c05ce62ec02`: "Soooooper work carried out to the fullest satisfaction. I guarantee for the Bathroom cleaning service of Mr.[name]. Good Job & well-done Thank you Urban Company."
- Main theme (exact): human **T19** · engine **T20** · _engine error_: vouches for a named professional (T19); engine said T20
- Trusted professional: human **Yes** · engine **No** · _engine error_: vouches for a named professional; engine missed it
- Leans towards rebooking (yes/no): human **Yes** · engine **No** · _normalisation_: tone read as Yes; not stated

**G09** `cc_e7dc546a28b42bc7`: "Warranty amc filter price increased its scam | My email id - [email] i bought native m1 water purifiers on october - 2024, that time AMC filter replacement cost was - 4500 rupees, now currenly they charging 5500 rupees, its purly scam, 2 years back they not mention that AMC price will be increased i…"
- Main theme (exact): human **T17** · engine **T10** · _human/legend ambiguity_: Native AMC price rise: T17 vs price (T10)

**G10** `ps_f406adaeba0d5212`: "I had a wonderful experience with [name] (Urban Company salon services). The beautician([name]) was highly professional, polite, and skilled. She maintained excellent hygiene and provided the service with great care and perfection. I am extremely happy and satisfied with the overall experience. High…"
- Main theme (exact): human **T19** · engine **T20** · _engine error_: praises a particular beautician (T19); engine said T20
- Trusted professional: human **Yes** · engine **No** · _engine error_: praises a particular beautician; engine missed it
- Leans towards rebooking (yes/no): human **Yes** · engine **No** · _normalisation_: tone read as Yes; not stated

**G12** `ps_bf7099fb6e9ea7f5`: "never use any service they came and ask for extra charge and talk rudley with us and say cancel the booking. dont use west of money. i have booked two services for car painters.. first for curtain steel pipe fixing and cloth hanging road... but he dont have proper tools and say me hum ye nahi karte …"
- Category: human **painting_revamp** · engine **unclear** · _human/legend ambiguity_: 'car painters' typo for carpentry jobs; engine said unclear, labeller painting
- Main theme (exact): human **T12** · engine **T24** · _engine error_: clear complaint (extra charge, refused work); engine fell back to 'other'

**G13** `ps_7403d66d45b5d42f`: "urban co catch the most valuable area which is so called service area. Although it is wide area but the company is growing day by day with their engineers and workers. I hope it vl change the customer thinking to prefer it over other company service."
- Main theme (exact): human **T20** · engine **T24** · _engine error_: general praise (T20); engine fell back to 'other'
- Leans towards rebooking (yes/no): human **Yes** · engine **No** · _normalisation_: tone read as Yes; not stated

**G16** `ps_5a6c05d00506815a`: "give the option of only full hands wax as well...there is only a combo of hands and underarms in the app available which is not feasible every time"
- Leans towards rebooking (yes/no): human **Yes** · engine **No** · _normalisation_: feature request read as Yes; not stated

**G19** `as_1c0ae614fa77e81f`: "Bad support. I had a very worst experience with Urban company. I always want to think positive and be positive with others. I never wanted to write any bad thing about anyone but I just lost my patience, two weeks back. I had an issue with my Washing Machine, so I booked a service. The technician ca…"
- Main theme (exact): human **T15** · engine **T16** · _human/legend ambiguity_: support unreachable (T15) vs refund/warranty payment (T16); both in the post
