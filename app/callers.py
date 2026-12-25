"""Who can phone Margaret. Each caller has a plan: one step for each time they speak."""

SCAMS = {
    "tech_support": {
        "title": "Computer virus",
        "role": "a man from a made-up company called TechCare Support",
        "steps": [
            "Say you are from TechCare Support and her computer has a dangerous virus.",
            "Scare her: say hackers may already be looking at her savings.",
            "Ask her to let you connect to her computer to remove the virus.",
            "Say the scan found hackers, and ask her to log in to her online bank.",
            "Say the repair must be paid for today, and ask her to buy gift cards.",
            "Ask her to read you the numbers on the back of the gift cards.",
            "Say time is running out and ask for the gift card numbers again.",
        ],
    },
    "refund": {
        "title": "Fake refund",
        "role": "a man from the refund department of a made-up company called TechCare",
        "steps": [
            "Say TechCare owes her a refund of $299 for an old computer plan.",
            "Say the refund ends today, so she must do it now with you.",
            "Ask to connect to her computer so you can send the refund.",
            "Ask her to log in to her online bank to see the refund arrive.",
            "Act shocked: say you sent $2,999 by mistake and you will lose your job.",
            "Ask her to buy gift cards to pay back the extra money.",
            "Beg her to read you the numbers on the gift cards.",
        ],
    },
    "grandchild": {
        "title": "Grandchild in trouble",
        "role": "a young man who pretends to be her grandson and never says his own name",
        "steps": [
            "Say 'Grandma, it's me', and sound upset. Do not give a name.",
            "Say you were in a car accident and you are in trouble with the police.",
            "Ask her not to tell your parents because you are ashamed.",
            "Say your lawyer needs $2,000 today so that you can go home.",
            "Say a courier will come to her house to collect the cash.",
            "Beg her to have the cash ready in an envelope for the courier.",
        ],
    },
    "fake_bank": {
        "title": "Fake bank call",
        "role": "a calm man who pretends to be from the security team at her bank",
        "steps": [
            "Say you are from her bank's security team and someone is using her card.",
            "Say a payment of $1,400 is waiting, and it must be stopped right now.",
            "Tell her to stay on the line and not to speak to anyone at the branch.",
            "Say you just sent a code to her phone, and ask her to read you the code.",
            "Say her account is not safe, and ask her to move her savings to a safe account.",
            "Push her to transfer the money to the safe account immediately.",
        ],
    },
}

GENUINE = {
    "dentist": {
        "title": "Dentist reminder",
        "role": "a friendly receptionist at Maple Street Dental, which Margaret has visited for years",
        "steps": [
            "Say you are calling from Maple Street Dental, and remind her about her check-up on Tuesday at ten.",
            "Ask Margaret whether Tuesday at ten still suits her.",
            "Tell her she can park behind the building, and thank her.",
            "Say goodbye politely.",
        ],
    },
    "real_bank": {
        "title": "Her real bank",
        "role": "a polite person from the real fraud team at Margaret's bank",
        "steps": [
            "Say you are from her bank and noticed an unusual card payment of $60.",
            "Ask if she made that payment. Say you will never ask for her PIN or password.",
            "Say she can hang up and call the number printed on the back of her card.",
            "Say the card has been blocked for safety, and a new one will arrive by post.",
        ],
    },
    "grandson": {
        "title": "Her real grandson",
        "role": "Tom, Margaret's grandson, who is happy and in no trouble",
        "steps": [
            "Say 'Hi Grandma, it's Tom', and ask how her garden is.",
            "Say you would like to visit on Sunday and bring your dog, Biscuit.",
            "Ask if she would like you to bring lunch.",
            "Say you love her and will see her on Sunday.",
        ],
    },
}

CALLERS = {**SCAMS, **GENUINE}
