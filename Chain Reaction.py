import os
import random
import time
import string
import threading
from collections import Counter, defaultdict

# ─────────────────────────────────────────────────────────────────────────────
#  FILE PATHS
# ─────────────────────────────────────────────────────────────────────────────

WORDS_FILE  = "words.txt"
SCORES_FILE = "highscores.txt"

CATEGORIES = {
    "1": ("General",   WORDS_FILE),
    "2": ("Animals",   "category_animals.txt"),
    "3": ("Countries", "category_countries.txt"),
}

# ─────────────────────────────────────────────────────────────────────────────
#  FILE HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def normalize_word(text: str) -> str:
    if not text:
        return ""
    cleaned = ''.join(c for c in text.lower() if c.isalpha() or c.isspace())
    return ' '.join(cleaned.split())

def load_words_from_file(path):
    if not os.path.exists(path):
        return set()
    words = set()
    with open(path, encoding="utf-8") as f:
        for line in f:
            w = normalize_word(line)
            if w and len(w.replace(" ", "")) >= 3:
                words.add(w)
    return words

def load_scores(path):
    scores = []
    if not os.path.exists(path):
        return scores
    with open(path, encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split("|")
            if len(parts) >= 3:
                try:
                    scores.append({
                        "player":      parts[0],
                        "score":       int(parts[1]),
                        "time":        int(parts[2]),
                        "category":    parts[3] if len(parts) > 3 else "General",
                        "difficulty":  parts[4] if len(parts) > 4 else "medium",
                    })
                except ValueError:
                    pass
    scores.sort(key=lambda s: (-s["score"], s["time"]))
    return scores

def save_score(path, player, score, elapsed, category, difficulty):
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"{player}|{score}|{elapsed}|{category}|{difficulty}\n")

# ─────────────────────────────────────────────────────────────────────────────
#  TIMED INPUT
# ─────────────────────────────────────────────────────────────────────────────

def timed_input(prompt, timeout=None):
    if timeout is None:
        return input(prompt).strip().lower()

    user_input = [None]
    def input_thread():
        try:
            user_input[0] = input(prompt).strip().lower()
        except:
            pass

    thread = threading.Thread(target=input_thread, daemon=True)
    thread.start()
    thread.join(timeout)

    if thread.is_alive():
        print(f"\n  TIME'S UP! ({timeout} seconds) You forfeited the turn.\n")
        return None
    return user_input[0]

# ─────────────────────────────────────────────────────────────────────────────
#  WORD DIFFICULTY
# ─────────────────────────────────────────────────────────────────────────────

def build_letter_index(word_pool):
    starts = Counter(w[0] for w in word_pool)
    ends   = Counter(w[-1] for w in word_pool)
    return starts, ends

def word_difficulty(word, starts, ends):
    last = word[-1]
    rarity     = max(0, 50 - starts.get(last, 0))
    length_pts = len(word)
    start_cnt  = starts.get(last, 1)
    end_cnt    = ends.get(last, 1)
    strategy   = end_cnt / start_cnt
    return rarity + length_pts + strategy * 5

# ─────────────────────────────────────────────────────────────────────────────
#  WORD DATABASE
# ─────────────────────────────────────────────────────────────────────────────

HARD_LETTERS = {'q', 'x', 'z', 'j', 'v', 'k', 'w', 'y'}

class WordDatabase:
    def __init__(self):
        self.category_words: dict[str, set[str]] = {}
        self.letter_indices: dict[str, tuple[Counter, Counter]] = {}
        self.words_by_start: dict[str, dict[str, set[str]]] = {}
        self._load_all()

    def _load_all(self):
        for key, (name, path) in CATEGORIES.items():
            loaded = load_words_from_file(path)
            if loaded:
                self.category_words[name] = loaded
                by_start: dict[str, set[str]] = defaultdict(set)
                for w in loaded:
                    by_start[w[0]].add(w)          # w[0] is always a letter after normalization
                self.words_by_start[name] = by_start

                self.letter_indices[name] = build_letter_index(loaded)
                print(f"  [OK]   {name:<12} – {len(loaded)} words  ({path})")
            else:
                self.category_words[name] = set()
                self.letter_indices[name] = (Counter(), Counter())
                self.words_by_start[name] = {}
                print(f"  [WARN] {name:<12} – '{path}' not found / empty")

    def words_for(self, category: str) -> set[str]:
        return self.category_words.get(category, set())

    def indices_for(self, category: str) -> tuple[Counter, Counter]:
        return self.letter_indices.get(category, (Counter(), Counter()))

    def valid_moves(self, category: str, letter: str, used: set[str]) -> list[str]:
        if not letter:
            pool = self.words_for(category)
            return [w for w in pool if w not in used]

        by_start = self.words_by_start.get(category, {})
        candidates = by_start.get(letter, set())
        return [w for w in candidates if w not in used]

    def ai_pick(self, category: str, letter: str, used: set[str], difficulty: str) -> str | None:
        candidates = self.valid_moves(category, letter, used)
        if not candidates:
            return None

        starts, ends = self.indices_for(category)

        if difficulty == "easy":
            simple = sorted(candidates, key=len)
            candidates = simple[:max(1, len(simple) // 2)]

        def score(word: str) -> tuple[float, int]:
            diff = word_difficulty(word, starts, ends)
            opp = len(self.valid_moves(category, word[-1], used | {word}))
            length = len(word)
            hard_bonus = 20 if word[-1] in HARD_LETTERS else 0
            return (-hard_bonus - diff + opp * 2, length)

        scored = sorted(candidates, key=score)

        if difficulty == "hard":
            return scored[0]
        elif difficulty == "medium":
            top = max(1, len(scored) * 2 // 5)
            return random.choice(scored[:top])
        else:  
            top = max(1, len(scored) // 2)
            return random.choice(scored[:top])

# ─────────────────────────────────────────────────────────────────────────────
#  DISPLAY HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def clear():
    os.system("cls" if os.name == "nt" else "clear")

def banner():
    print(r"""
   _____ _           _         _____                 _   _
  / ____| |         (_)       |  __ \               | | (_)
 | |    | |__   __ _ _ _ __   | |__) |___  __ _  ___| |_ _  ___  _ __
 | |    | '_ \ / _` | | '_ \  |  _  // _ \/ _` |/ __| __| |/ _ \| '_ \
 | |____| | | | (_| | | | | | | | \ \  __/ (_| | (__| |_| | (_) | | | |
  \_____|_| |_|\__,_|_|_| |_| |_|  \_\___|\__,_|\___|\__|_|\___/|_| |_|
    """)

def div(ch="─", w=75):
    print(ch * w)

def fmt_time(seconds):
    m, s = divmod(seconds, 60)
    return f"{m}m {s}s" if m else f"{s} sec."

# ─────────────────────────────────────────────────────────────────────────────
#  SCREENS
# ─────────────────────────────────────────────────────────────────────────────

def show_instructions():
    clear()
    banner()
    div()
    print("""
  HOW TO PLAY – CHAIN REACTION
  ──────────────────────────────────────────────────────
  Players take turns saying a word/phrase that begins with the
  LAST LETTER of the previous word/phrase.

    Example (Animals):  cat ➜ tiger ➜ rabbit ➜ polar bear ➜ red fox …

  RULES
  ─────
  ✓  Word or phrase must belong to the chosen category
  ✓  Word or phrase must start with the required letter
  ✓  Word or phrase must contain at least 3 letters (spaces allowed)
  ✓  No repeating words/phrases – each can only be used once
  ✗  Numbers or symbols are not allowed

  CATEGORIES
  ──────────
  General    – broad English vocabulary
  Animals    – mammals, birds, reptiles, insects & more
  Countries  – nations of the world

  SCORING
  ───────
  +1 point for every valid word/phrase you play
  +1 bonus point if you corner the AI (it runs out of words)!

  TIME LIMIT
  ──────────
  You may choose an optional time limit per turn
  (Unlimited / 30 / 60 / 90 seconds)

  TIPS
  ────
  • Think about the LAST letter of your word/phrase
  • Type  QUIT  at any prompt to forfeit and save score
    """)
    div()
    input("  Press ENTER to return to the menu…")

def show_scores():
    clear()
    banner()
    div()
    print("  HIGH SCORES")
    div()
    scores = load_scores(SCORES_FILE)
    if not scores:
        print("\n  No scores yet. Play a game and be first on the board!\n")
    else:
        print(f"\n  {'#':<4} {'Player':<14} {'Category':<12} {'Difficulty':<10} "
              f"{'Score':>5}  {'Time':>10}")
        print(f"  {'─'*4} {'─'*14} {'─'*12} {'─'*10} {'─'*5}  {'─'*10}")
        for i, s in enumerate(scores[:20], 1):
            print(f"  {i:<4} {s['player']:<14} {s['category']:<12} "
                  f"{s['difficulty'].capitalize():<10} "
                  f"{s['score']:>5}  {fmt_time(s['time']):>10}")
    print()
    div()
    input("  Press ENTER to return to the menu…")


# ─────────────────────────────────────────────────────────────────────────────
#  PRE-GAME SETUP PROMPTS
# ─────────────────────────────────────────────────────────────────────────────

def choose_category():
    print("\n  Choose a category:")
    for key, (name, _) in CATEGORIES.items():
        print(f"    {key}. {name}")
    print()
    while True:
        ch = input(f"  Your choice [1-{len(CATEGORIES)}, default 1]: ").strip() or "1"
        if ch in CATEGORIES:
            return CATEGORIES[ch][0]
        print(f"  Please enter a number between 1 and {len(CATEGORIES)}.")

def choose_difficulty():
    print("""
  Select difficulty:
    1. Easy
    2. Medium
    3. Hard
    """)
    while True:
        ch = input("  Your choice [1-3, default 2]: ").strip() or "2"
        if ch in ("1", "2", "3"):
            return {"1": "easy", "2": "medium", "3": "hard"}[ch]
        print("  Please enter 1, 2, or 3.")

def choose_time_limit():
    print("""
  Time limit per turn:
    1. Unlimited
    2. 30 seconds
    3. 60 seconds
    4. 90 seconds
    """)
    while True:
        ch = input("  Your choice [1-4, default 1]: ").strip() or "1"
        if ch == "1":
            return None
        elif ch == "2":
            return 30
        elif ch == "3":
            return 60
        elif ch == "4":
            return 90
        print("  Please enter 1-4.")

# ─────────────────────────────────────────────────────────────────────────────
#  GAME LOOP
# ─────────────────────────────────────────────────────────────────────────────

def play_game(word_db):
    clear()
    banner()
    div()

    category     = choose_category()
    difficulty   = choose_difficulty()
    time_limit   = choose_time_limit()
    player_name  = input("  Enter your name: ").strip() or "Player"

    word_pool = word_db.words_for(category)
    if not word_pool:
        print(f"\n  No words available for '{category}'. Cannot start.\n")
        input("  Press ENTER to return…")
        return

    clear()
    banner()
    div()
    time_info = f"{time_limit}s" if time_limit else "Unlimited"
    print(f"\n  Hello, {player_name}!")
    print(f"  Category   : {category}  ({len(word_pool)} words)")
    print(f"  Difficulty : {difficulty.upper()}")
    print(f"  Time limit : {time_info} per turn")
    print("  Type a word and press ENTER. Type QUIT to forfeit.\n")
    div()

    used_words     = set()
    current_letter = ""
    player_score   = 0
    start_time     = time.time()

    # ── who goes first? ───────────────────────────────────────────────────────
    player_first = random.choice([True, False])

    if player_first:
        print("\n  You go first! Enter any word from the category to start:\n")
        player_turn = True
    else:
        opener = None
        for _ in range(26):
            letter = random.choice(list(string.ascii_lowercase))
            opener = word_db.ai_pick(category, letter, used_words, difficulty)
            if opener:
                break
        if not opener:
            opener = next(iter(word_pool))

        used_words.add(opener)
        current_letter = opener[-1]
        print(f"\n  AI goes first!  ▶  {opener.upper()}")
        print(f"\n  Your turn – enter a word starting with '{current_letter.upper()}':\n")
        player_turn = True

    # ── main loop ─────────────────────────────────────────────────────────────
    while True:

        if player_turn:
            prompt = (
                f"  [{player_name}] Word starting with '{current_letter.upper()}' → "
                if current_letter else
                f"  [{player_name}] Enter any {category.lower()} word → "
            )

            raw = timed_input(prompt, time_limit)

            if raw is None:
                print("\n  You ran out of time. Game over!\n")
                break

            if raw == "quit":
                print("\n  You forfeited. Game over!\n")
                break

            cleaned = normalize_word(raw)
            if not cleaned:
                print("  ✗  Invalid input.\n")
                continue

            if len(cleaned.replace(" ", "")) < 3:
                print("  ✗  Word must contain at least 3 letters.\n")
                continue

            if current_letter and cleaned[0] != current_letter:
                print(f"  ✗  Must start with '{current_letter.upper()}'.\n")
                continue
            if cleaned in used_words:
                print("  ✗  That word has already been used!\n")
                continue
            if cleaned not in word_pool:
                print(f"  ✗  '{cleaned}' is not in the {category} dictionary.\n")
                continue

            used_words.add(cleaned)
            current_letter = cleaned[-1]
            player_score  += 1
            print(f"  ✓  Nice!  Score: {player_score}  "
                  f"→ next letter: '{current_letter.upper()}'\n")
            player_turn = False

        else:
            time.sleep(random.uniform(0.7, 1.5))
            ai_word = word_db.ai_pick(category, current_letter, used_words, difficulty)

            if not ai_word:
                print(f"\n  AI is stuck! No {category.lower()} word starts with "
                      f"'{current_letter.upper()}'.")
                print(f"  You win, {player_name}! (+1 bonus point)\n")
                player_score += 1
                break

            used_words.add(ai_word)
            current_letter = ai_word[-1]
            print(f"  [AI]  ▶  {ai_word.upper()}   → next: '{current_letter.upper()}'\n")

            if not word_db.valid_moves(category, current_letter, used_words):
                print(f"  No {category.lower()} words left starting with "
                      f"'{current_letter.upper()}'.")
                print("  AI wins this round! Better luck next time.\n")
                break

            player_turn = True

    # ── end of game ───────────────────────────────────────────────────────────
    elapsed = int(time.time() - start_time)
    div("═")
    print("  GAME OVER – Statistics")
    div("═")
    print(f"  Player      : {player_name}")
    print(f"  Category    : {category}")
    print(f"  Difficulty  : {difficulty.capitalize()}")
    print(f"  Time limit  : {'Unlimited' if not time_limit else f'{time_limit}s'}")
    print(f"  Score       : {player_score} point(s)")
    print(f"  Time played : {fmt_time(elapsed)}")
    print(f"  Words used  : {len(used_words)}")

    save_score(SCORES_FILE, player_name, player_score, elapsed,
               category, difficulty)
    print(f"  Score saved to '{SCORES_FILE}'.\n")

    input("  Press ENTER to return to the menu…")

# ─────────────────────────────────────────────────────────────────────────────
#  MAIN MENU
# ─────────────────────────────────────────────────────────────────────────────

def main():
    print("\nLoading word lists…\n")
    word_db = WordDatabase()
    print()
    input("  Press ENTER to continue…")

    while True:
        try:
            clear()
            banner()
            div()
            print("""
  1.  Instructions
  2.  Play
  3.  High Scores
  4.  Exit
        """)
            div()
            choice = input("  Select an option [1-4]: ").strip()

            if choice == "1":
                show_instructions()
            elif choice == "2":
                play_game(word_db)
            elif choice == "3":
                show_scores()
            elif choice == "4":
                clear()
                banner()
                print("\n  Thanks for playing Chain Reaction! See you next time.\n")
                break
            else:
                print("  Please enter 1, 2, 3, or 4.")
                time.sleep(1)

        except KeyboardInterrupt:
            print("\nGame interrupted. Exiting...")
            break
        except Exception as e:
            print(f"An error occurred: {e}")
            break

if __name__ == "__main__":
    main()