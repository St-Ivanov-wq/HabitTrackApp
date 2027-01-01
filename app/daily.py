"""Daily rotating content: word of the day, journal prompt and productivity tip.

Built-in lists keep this free. The pick is deterministic per date, so everyone
sees the same word on the same day and it never costs an API call.
"""
from datetime import date

WORDS = [
    ("serendipity", "noun", "Finding something good without looking for it.", "Meeting my mentor at that café was pure serendipity."),
    ("ephemeral", "adjective", "Lasting for a very short time.", "The ephemeral beauty of a sunset."),
    ("perspicacious", "adjective", "Having a ready insight into things; shrewd.", "A perspicacious reader spots the twist early."),
    ("equanimity", "noun", "Mental calmness, especially in a difficult situation.", "She met the bad news with equanimity."),
    ("sonder", "noun", "The realisation that every passer-by has a life as complex as your own.", "Sitting on the train, I felt a wave of sonder."),
    ("meticulous", "adjective", "Showing great attention to detail.", "He kept meticulous notes for every lecture."),
    ("resilience", "noun", "The capacity to recover quickly from difficulties.", "Resilience grows a little with every setback you handle."),
    ("ubiquitous", "adjective", "Present, appearing, or found everywhere.", "Smartphones have become ubiquitous."),
    ("laconic", "adjective", "Using very few words.", "His laconic reply was just 'Fine.'"),
    ("quintessential", "adjective", "Representing the most perfect example of a quality.", "The quintessential Sunday morning: coffee and a book."),
    ("petrichor", "noun", "The pleasant smell after rain falls on dry ground.", "I opened the window to let in the petrichor."),
    ("diligent", "adjective", "Having or showing care in one's work or duties.", "Diligent practice beats occasional bursts of effort."),
    ("eloquent", "adjective", "Fluent or persuasive in speaking or writing.", "She gave an eloquent defence of her thesis."),
    ("pragmatic", "adjective", "Dealing with things sensibly and realistically.", "Let's take a pragmatic approach and ship the simple version."),
    ("tenacious", "adjective", "Holding firmly to a goal; persistent.", "Tenacious learners keep going after the first failure."),
    ("lucid", "adjective", "Expressed clearly; easy to understand.", "Her explanation was lucid and short."),
    ("candor", "noun", "The quality of being open and honest.", "I appreciated his candor about the project's risks."),
    ("alacrity", "noun", "Brisk and cheerful readiness.", "She accepted the challenge with alacrity."),
    ("ineffable", "adjective", "Too great to be expressed in words.", "The view from the summit was ineffable."),
    ("mellifluous", "adjective", "Sweet or musical; pleasant to hear.", "A mellifluous voice on the radio."),
    ("sanguine", "adjective", "Optimistic, especially in a bad situation.", "He remained sanguine about the exam results."),
    ("cogent", "adjective", "Clear, logical and convincing.", "She made a cogent argument for a four-day week."),
    ("zeal", "noun", "Great energy or enthusiasm for a cause.", "He tackled the new hobby with zeal."),
    ("fortitude", "noun", "Courage in pain or adversity.", "Finishing the marathon took real fortitude."),
    ("magnanimous", "adjective", "Generous or forgiving, especially to a rival.", "She was magnanimous in victory."),
    ("ebullient", "adjective", "Cheerful and full of energy.", "The team was ebullient after the launch."),
    ("assiduous", "adjective", "Showing great care and perseverance.", "Assiduous revision paid off in the final."),
    ("halcyon", "adjective", "Denoting a period of time that was idyllically happy.", "The halcyon days of summer break."),
    ("nuance", "noun", "A subtle difference in meaning or expression.", "Good writing lives in the nuance."),
    ("catalyst", "noun", "Something that causes an important change.", "That book was the catalyst for my career change."),
    ("introspection", "noun", "Examination of one's own thoughts and feelings.", "Journaling is a daily habit of introspection."),
    ("gregarious", "adjective", "Fond of company; sociable.", "Her gregarious nature made the party fun."),
    ("vicarious", "adjective", "Experienced through another person.", "I took vicarious joy in my friend's success."),
    ("juxtaposition", "noun", "Placing two things together for contrasting effect.", "The juxtaposition of old and new buildings."),
    ("benevolent", "adjective", "Well meaning and kindly.", "A benevolent neighbour who waters everyone's plants."),
    ("indefatigable", "adjective", "Persisting tirelessly.", "An indefatigable volunteer."),
    ("wanderlust", "noun", "A strong desire to travel.", "Wanderlust hits hardest in January."),
    ("clandestine", "adjective", "Kept secret or done secretively.", "A clandestine plan for a surprise party."),
    ("effervescent", "adjective", "Vivacious and enthusiastic.", "His effervescent personality lit up the room."),
    ("stoic", "adjective", "Enduring hardship without showing feelings or complaining.", "She stayed stoic through the long queue."),
    ("hiraeth", "noun", "(Welsh) A homesickness for a home you can't return to.", "Old photos fill me with hiraeth."),
    ("kaizen", "noun", "(Japanese) Continuous improvement through small steps.", "One page a day is kaizen in action."),
    ("flâneur", "noun", "Someone who strolls around observing life.", "On Sundays I play the flâneur in the old town."),
    ("acumen", "noun", "The ability to make good judgements quickly.", "Her business acumen impressed the investors."),
    ("verisimilitude", "noun", "The appearance of being true or real.", "The film's verisimilitude made it gripping."),
    ("cathartic", "adjective", "Providing psychological relief through expression.", "Writing it all down was cathartic."),
    ("audacious", "adjective", "Showing a willingness to take bold risks.", "An audacious plan to learn Japanese in a year."),
    ("tranquil", "adjective", "Free from disturbance; calm.", "A tranquil morning before anyone else woke up."),
    ("prolific", "adjective", "Producing much fruit, work or results.", "A prolific writer who journals every day."),
    ("synergy", "noun", "Combined effect greater than the sum of the parts.", "Sleep and exercise have real synergy."),
]

PROMPTS = [
    "What's one thing you're looking forward to this week?",
    "What drained your energy today, and what gave it back?",
    "Describe a small win from today, however tiny.",
    "What would make tomorrow 1% better than today?",
    "Who made your day better recently, and how?",
    "What's something you've been avoiding? What's the first tiny step?",
    "What are three things you're grateful for right now?",
    "When did you feel most focused today? What was different?",
    "What's a worry on your mind? How likely is the worst case, really?",
    "What did you learn today that surprised you?",
    "If today had a title, what would it be?",
    "What habit are you proudest of keeping? Why does it matter to you?",
    "How did you take care of your body today?",
    "What would your future self thank you for doing this week?",
    "What's one thing you can let go of?",
    "Describe your ideal day. Which part can you do tomorrow?",
    "What made you laugh recently?",
    "Where did your time go today? Is that where you wanted it to go?",
    "What's a conversation you need to have?",
    "What does 'a good week' look like for you right now?",
]

TIPS = [
    "Two-minute rule: if a task takes under two minutes, do it now.",
    "Eat the frog: do your hardest task first, while your willpower is fresh.",
    "Time-block tomorrow tonight. A plan made the evening before beats a morning scramble.",
    "Pick one 'must-do' for the day. Everything else is a bonus.",
    "Habit stacking: attach a new habit to one you already do (\"after coffee, I read one page\").",
    "Work in 25-minute focus sprints with 5-minute breaks (the Pomodoro technique).",
    "Keep your phone in another room during deep work.",
    "Never miss twice. Missing a habit once is an accident; twice is a new pattern.",
    "Make the habit so small you can't say no: one push-up, one sentence, one minute.",
    "Review your week every Sunday: what worked, what didn't, what's next.",
    "Batch similar tasks (emails, errands, calls) into one block.",
    "Write down tomorrow's top three tasks before you stop working.",
    "Use a 'done list' as well as a to-do list. Progress is motivating.",
    "Protect your sleep. It's the multiplier on every other habit.",
    "Decide once: turn repeated decisions (what to eat, when to train) into defaults.",
]


def pick(items: list, day: date, salt: int = 0):
    return items[(day.toordinal() * 7 + salt) % len(items)]


def daily_bundle(day: date | None = None) -> dict:
    day = day or date.today()
    word, pos, definition, example = pick(WORDS, day)
    return {
        "date": day.isoformat(),
        "word": {"word": word, "part_of_speech": pos, "definition": definition, "example": example},
        "prompt": pick(PROMPTS, day, salt=3),
        "tip": pick(TIPS, day, salt=5),
    }
