"""Redact individual person names (professionals, staff, customers) from text.

Two detectors, both conservative:
  1. A list of common Indian first names, matched as whole words when the word is
     capitalised, OR (any case) when it sits right after a cue word such as
     "professional", "technician", "thanks to", "named", "didi", "bhaiya".
  2. Any capitalised word right after a cue word, unless it is on the stoplist
     (brands, products, cities, services, common English words).
Matches become "[name]". A following capitalised surname is folded in.

Usage:
  python scripts/redact_names.py --review   # print every hit with context, change nothing
  python scripts/redact_names.py            # redact in place across published files, log counts
Imported by clean_combine.py so re-running the cleaning keeps names out.
"""
import argparse
import os
import re
from collections import Counter

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

FIRST_NAMES = set("""
aarav aarti aakash abhay abhishek aditi aditya ajay ajit akash akhil akshay alok aman amar amit amita amol
amrita anand anil anita anjali ankit ankita ankur anmol anshul anu anuj anupam anurag anusha aparna arjun arpit
arun aruna arvind asha ashish ashok ashutosh ashwin atul avinash ayesha ayush babita babu balaji bhanu bharat
bhavana bhavna bhupendra bindu brijesh chandan chandra chetan chirag deepa deepak deepika deepti dev devendra
dharmendra dhruv dilip dinesh divya durga farhan faisal gaurav gautam geeta geetha girish gopal govind gaurangi
gulshan gunjan hari harish harsh harsha hemant hema himanshu imran indu irfan ishaan ishita jagdish jaya jayant
jitendra jyoti kajal kamal kamala kapil karan karthik kartik kavita kavya keshav kiran kishore komal krishna
kunal lakshmi lalit lata madhu mahesh mahendra manish manisha manju manoj meena meera megha mohan mohit monika
mukesh murali nagesh naina naveen navin neelam neeraj neha nidhi nikhil nikita nilesh nisha nitin nitesh pallavi
pankaj param parul pawan payal pinky pooja poonam prabhu pradeep prakash pramod pranav prashant praveen pravin
preeti prem priya priyanka puja pushpa rachna rahul raj rajan rajat rajesh rajeev rajiv rajni raju rakesh ramesh
rani ranjana ravi reena rekha renu reshma rinku ritu rohan rohit roshan ruchi rupa sachin sagar sahil sakshi
salman sameer samir sandeep sangeeta sanjay sanjeev sanju santosh sarika sarita satish saurabh seema shalini
shankar sharad shashi shekhar shilpa shiva shivam shobha shraddha shreya shubham shweta siddharth simran sneha
sohail sonali sonam sonia sonu subhash sudha sudhir suman sumit sunil sunita suraj suresh sushma swati tanvi
tarun tushar uday uma umesh usha varsha varun vijay vikas vikram vimal vinay vineet vinod vipin vishal vivek
yash yogesh zoya ramya mamta mamata shabnam shanti sapna rupali vandana jyothi lavanya madhavi padma radha
savita sudha tara vaishali vidya nagma reshmi soni guddu raju pappu bablu munna chhotu sonal rashmi shruti
prudvi prithvi pruthvi mahadevi kamble abdul afreen ahmed amarjeet ambika anand ankita anwar archana arvind ashraf aziz bablu baldev balwinder basavaraj bhagyashree chandru chhaya chintu dipika divya fahad faizan farida ganesh gayatri geetanjali golu gopi gurpreet hamid hanumanth harpreet hasan heena hemlata hina hussain indira irshad ismail jagan jaswinder jaya kabir kalpana kamini kamla kanchan kavitha khalid kuldeep kumar kusum lalitha laxmi lokesh madhuri mahesh mala malti mamta manjula manjunath manpreet mansi meenakshi minakshi mohammad mohammed mohd mohini montu murugan nagaraj namrata nandini naresh nasreen nataraj naushad navdeep naved nawaz nazia neelima nirmala paramjit parvati parveen pinki pintu poornima prabhakar prachi pratibha preeti priti priyanka radhika raghu raja rajeshwari rajni ramesh ramu ranga ranjana ranjit rashmi rehan rekha rina rita rizwan roshni rubina rukhsar rupa sadhana sadiq sakina salma sana sangita sanjana santoshi sapna sarla saroj sathish savita seema selvam senthil shabana shahnaz shakeel shakuntala shanthi sharmila sheela shilpi shiva shivani shoaib shobha shraddha shubha siva sneha sohail sonia sonu sowmya srinivas subhashini suchitra sudarshan sujata sukhwinder sulochana sumitra sunanda suresh sushila swapna tabassum tanuja tariq tinku tripti urmila urvashi usha vanita vasudha venkat venkatesh vidya vignesh vijaya vinayak yamini yusuf zarina zubair asif arif aslam akbar anwar javed rashid sajid shahid wasim zaheer mustafa nadeem
""".split())

CUE = (r"(?:professional|pro|technician|tech|beautician|therapist|stylist|expert|partner|staff|agent|executive|"
       r"cleaner|maid|helper|plumber|electrician|carpenter|painter|lady|guy|boy|girl|didi|bhaiya|bhai|ji|sir|"
       r"madam|mam|ma'am|named|name is|name was|thanks to|thank you|thankyou|thanks|kudos to|shoutout to|"
       r"shout out to|special thanks|appreciate|recommend|mainly|especially|by|with|like)")
STRONG_CUE = (r"(?:professional|technician|beautician|therapist|stylist|cleaner|maid|helper|plumber|electrician|"
              r"carpenter|painter|didi|bhaiya|named|name is|name was|thanks to|kudos to|shoutout to|shout out to|"
              r"special thanks to|mr|mrs|ms|miss)")

STOP = set("""
urban company uc urbanclap clap app native ro lock instahelp insta help prime plus membership google play store
apple iphone android india indian delhi mumbai bangalore bengaluru pune hyderabad chennai kolkata gurgaon gurugram
noida ghaziabad faridabad thane navi lucknow jaipur ahmedabad surat indore bhopal patna chandigarh kochi kerala
the a an and or but if so very really good great best worst bad nice excellent amazing awesome super poor
service services team support customer care professional professionals technician technicians i we you he she
they it this that my our your his her their me us him them all every any some no not one two three first
ac washing machine fridge tv geyser chimney purifier water salon spa massage cleaning pest control painting
plumber electrician carpenter maid cook help helper booking booked slot time day today morning evening
thank thanks thankyou regards sir madam mam ji bhai didi bhaiya ok okay please kindly also again overall
facial waxing haircut pedicure manicure makeup bleach cleanup threading hair kitchen bathroom sofa carpet
mr mrs ms miss dr lady guy boy girl partner partners staff expert experts work job experience rating ratings
lg samsung whirlpool voltas daikin kent aquaguard livpure blue star bluestar godrej haier ifb bosch panasonic
hindi english tamil telugu kannada malayalam marathi bengali gujarati punjabi diwali holi
ria snabbit pronto uber ola swiggy zomato amazon flipkart sony instant direct cash unavailable senior permanent
account nepal lift laptop grinder even electronic electrical har sincere broke drainage shelve polite about for how called simple visit absolutely handyman named loved repair charges just fitting said
monday tuesday wednesday thursday friday saturday sunday january february march april may june july august
september october november december
""".split())

NAME_TOKEN = r"[A-Za-z][a-z]{2,14}"
CUE_THEN_WORD = re.compile(rf"(?i:\b{CUE}\b)[\s,:-]+(?:(?i:mr|mrs|ms|miss)\.?\s*)?({NAME_TOKEN}(?:\s+[A-Z][a-z]{{2,14}})?)")
STRONG_THEN_WORD = re.compile(rf"(?i:\b{STRONG_CUE}\b)\.?[\s,:-]+(?:(?i:mr|mrs|ms|miss)\.?\s*)?({NAME_TOKEN}(?:\s+[A-Z][a-z]{{2,14}})?)")
START_NAME = re.compile(r"(?:^|[.!?]\s+)([A-Za-z][a-z]{2,14})(?=\s+(?:was|is|has|had|did|came|didi|ji|bhaiya|mam|madam|sir)\b)", re.I)
LIST_WORD = re.compile(r"\b([A-Z][a-z]{2,14})(\s+[A-Z][a-z]{2,14})?\b")


FESTIVAL_NEXT = re.compile(r"\s+(?:chaturthi|puja|pooja|jayanti|navami|ashtami|aarti|temple|mandir|nagar|colony|road)\b", re.I)


def find_hits(text):
    """Return list of (start, end, name) spans to redact."""
    if not isinstance(text, str) or not text:
        return []
    spans = []
    # 2) capitalised (or listed) word right after a cue
    for m in CUE_THEN_WORD.finditer(text):
        name = m.group(1)
        first = name.split()[0]
        is_listed = first.lower() in FIRST_NAMES
        is_cap = first[0].isupper()
        if first.lower() in STOP:
            continue
        strong = STRONG_THEN_WORD.match(text, m.start()) is not None
        if is_listed or (is_cap and strong):
            # drop a trailing second word if it's a stop word
            parts = name.split()
            if len(parts) == 2 and parts[1].lower() in STOP:
                parts = parts[:1]
            s = m.start(1)
            spans.append((s, s + len(" ".join(parts)), " ".join(parts)))
    # 1) capitalised listed first names anywhere (plus a capitalised surname)
    for m in LIST_WORD.finditer(text):
        first, second = m.group(1), (m.group(2) or "").strip()
        if first.lower() in FIRST_NAMES and first.lower() not in STOP:
            if FESTIVAL_NEXT.match(text, m.end(1)):  # "Ganesh Chaturthi", "Lakshmi Nagar"
                continue
            end = m.end(1)
            if second and second.lower() not in STOP:
                end = m.end(2)
            spans.append((m.start(1), end, text[m.start(1):end]))
    # 3) listed name in any case at text/sentence start, followed by was/is/has/did/came...
    for m in START_NAME.finditer(text):
        if m.group(1).lower() in FIRST_NAMES and m.group(1).lower() not in STOP:
            spans.append((m.start(1), m.end(1), m.group(1)))
    # merge overlaps
    spans.sort()
    merged = []
    for s, e, n in spans:
        if merged and s <= merged[-1][1]:
            ps, pe, pn = merged[-1]
            merged[-1] = (ps, max(pe, e), text[ps:max(pe, e)])
        else:
            merged.append((s, e, n))
    return merged


def redact_names(text, log=None):
    hits = find_hits(text)
    if not hits:
        return text
    out, last = [], 0
    for s, e, _ in hits:
        out.append(text[last:s])
        out.append("[name]")
        last = e
    out.append(text[last:])
    if log is not None:
        log["person_name"] += len(hits)
    return "".join(out)


# published files and the text columns to clean (post_id / row order never change)
TARGETS = {
    "data/clean/posts.csv": ["title", "text"],
    "data/clean/playstore_full_clean.csv": ["title", "text"],
    "data/tagged/posts_tagged_gemini.csv": ["evidence_quote", "theme_other_description", "household_cue"],
    "data/tagged/posts_tagged.csv": ["evidence_quote", "theme_other_description", "household_cue"],
    "golden/golden_set.csv": ["text"],
    "golden/golden_engine_gemini.csv": ["evidence_quote", "theme_other_description", "household_cue"],
    "golden/golden_engine_groq.csv": ["evidence_quote", "theme_other_description", "household_cue"],
    "golden/golden_engine_gemini_p1.csv": ["evidence_quote", "theme_other_description", "household_cue"],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--review", action="store_true")
    args = ap.parse_args()
    total = Counter()
    for rel, cols in TARGETS.items():
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            continue
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
        n_before = len(df)
        file_log = Counter()
        for c in cols:
            if c not in df.columns:
                continue
            if args.review:
                for v in df[c]:
                    for s, e, name in find_hits(v):
                        print(f"{rel}:{c} | {name!r} | ...{v[max(0, s - 40):e + 25]!r}")
            else:
                df[c] = df[c].map(lambda v: redact_names(v, file_log))
        if not args.review:
            assert len(df) == n_before
            df.to_csv(path, index=False, encoding="utf-8")
            total[rel] = file_log["person_name"]
    if not args.review:
        with open(os.path.join(ROOT, "data", "clean", "redaction_log.txt"), "a", encoding="utf-8") as f:
            f.write("\nPerson-name pass (scripts/redact_names.py), names replaced with [name]:\n")
            for rel, n in total.items():
                f.write(f"  {rel}: {n}\n")
        print(dict(total))


if __name__ == "__main__":
    main()
