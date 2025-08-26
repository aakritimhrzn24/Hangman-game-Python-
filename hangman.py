import tkinter as tk
from tkinter import messagebox
import random
import sqlite3
import requests
import os

DB_FILE = "hangman.db"

# -------------------- DATABASE --------------------
def initialize_db():
    create_new_db = not os.path.exists(DB_FILE)
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    # Users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            role TEXT NOT NULL
        )
    ''')

    # Words table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS words (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            word TEXT NOT NULL UNIQUE,
            description TEXT
        )
    ''')

    # High scores table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS high_scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            score INTEGER NOT NULL,
            username TEXT NOT NULL
        )
    ''')

    conn.commit()

    if create_new_db:
        import_easy_words(cursor)
        cursor.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
                       ("admin", "admin123", "admin"))
        conn.commit()

    conn.close()

def import_easy_words(cursor):
    easy_words = {
        "animals": {
            "DOG": "A loyal domesticated mammal.",
            "CAT": "A small domesticated feline.",
            "LION": "A large carnivorous feline with a mane.",
            "ELEPHANT": "The largest land animal with a trunk.",
            "HORSE": "A strong domesticated animal used for riding or work.",
            "TIGER": "A large striped feline found in Asia.",
            "GIRAFFE": "A tall African mammal with a long neck.",
            "ZEBRA": "An African horse with black-and-white stripes."
        },
        "foods": {
            "PIZZA": "Italian dish with toppings on flatbread.",
            "APPLE": "A round fruit with red or green skin.",
            "BREAD": "Staple food made from flour and water baked.",
            "BURGER": "A sandwich consisting of cooked patties of meat.",
            "BANANA": "A long curved fruit with yellow skin.",
            "ORANGE": "A citrus fruit with tough bright rind.",
            "SALAD": "A cold dish of mixed vegetables.",
            "PASTA": "Italian food made from wheat dough."
        },
        "vehicles": {
            "CAR": "A road vehicle with four wheels.",
            "BUS": "A large motor vehicle carrying passengers.",
            "BICYCLE": "A vehicle with two wheels powered by pedaling.",
            "MOTORCYCLE": "A two-wheeled motor vehicle.",
            "TRUCK": "A large vehicle for transporting goods.",
            "SCOOTER": "A two-wheeled vehicle with a step-through frame.",
            "TRAIN": "A series of connected vehicles running on rails.",
            "AIRPLANE": "A powered flying vehicle with fixed wings."
        },
        "technical": {
            "ALGORITHM": "A step-by-step procedure for solving a problem.",
            "VARIABLE": "A storage location for data in programming.",
            "FUNCTION": "A reusable block of code that performs a task.",
            "LOOP": "A programming structure for repeating code.",
            "ARRAY": "A collection of elements of the same type.",
            "CLASS": "A blueprint for creating objects in OOP.",
            "OBJECT": "An instance of a class.",
            "STRING": "A sequence of characters.",
            "BOOLEAN": "A true/false data type.",
            "DEBUGGING": "Finding and fixing errors in code.",
            "COMPILER": "A program that converts code into executable form.",
            "FRAMEWORK": "A set of tools and libraries for development.",
            "DATABASE": "An organized collection of data.",
            "RECURSION": "A function calling itself.",
            "STACK": "A data structure that follows LIFO principle."
        }
    }

    for category_words in easy_words.values():
        for word, desc in category_words.items():
            try:
                cursor.execute("INSERT INTO words (word, description) VALUES (?, ?)", (word, desc))
            except sqlite3.IntegrityError:
                pass

def load_words_from_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('SELECT word, description FROM words')
    rows = cursor.fetchall()
    conn.close()
    return {w: d for w, d in rows}

def get_high_score_db(username):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('SELECT MAX(score) FROM high_scores WHERE username=?', (username,))
    max_score = cursor.fetchone()[0]
    conn.close()
    return max_score if max_score else 0

def save_high_score_db(score, username):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('INSERT INTO high_scores (score, username) VALUES (?, ?)', (score, username))
    conn.commit()
    conn.close()

# -------------------- FETCH WORD FROM API --------------------
def fetch_word_from_api():
    try:
        word = requests.get("https://random-word-api.herokuapp.com/word?number=1").json()[0].upper()
        desc_response = requests.get(f"https://api.dictionaryapi.dev/api/v2/entries/en/{word}")
        if desc_response.status_code == 200:
            data = desc_response.json()
            meaning = data[0]["meanings"][0]["definitions"][0]["definition"]
        else:
            meaning = "No description available."
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO words (word, description) VALUES (?, ?)", (word, meaning))
            conn.commit()
        except sqlite3.IntegrityError:
            pass
        conn.close()
        return word, meaning
    except:
        return None, None

# -------------------- HANGMAN GAME --------------------
class HangmanGame:
    def __init__(self, root, username, role):
        self.root = root
        self.username = username
        self.role = role
        self.root.title("🎮 Hangman Game")
        self.root.geometry("700x750")

        self.words = load_words_from_db()
        self.high_score = get_high_score_db(username)
        self.current_score = 0

        tk.Label(root, text=f"Welcome {username}!", font=("Arial", 18)).pack(pady=10)
        self.high_score_label = tk.Label(root, text=f"🏆 High Score: {self.high_score}")
        self.high_score_label.pack()
        self.current_score_label = tk.Label(root, text=f"💰 Current Score: {self.current_score}")
        self.current_score_label.pack()

        # Category selection
        tk.Label(root, text="Select Category:").pack(pady=5)
        self.category_var = tk.StringVar(value="All")
        categories = ["All", "Animals", "Foods", "Vehicles", "Technical"]
        self.category_menu = tk.OptionMenu(root, self.category_var, *categories, command=self.change_category)
        self.category_menu.pack()

        self.word_label = tk.Label(root, text="", font=("Arial", 30))
        self.word_label.pack(pady=20)
        self.description_label = tk.Label(root, text="", wraplength=600, fg="blue")
        self.description_label.pack(pady=10)
        self.attempts_label = tk.Label(root, text="")
        self.attempts_label.pack()

        self.keyboard_frame = tk.Frame(root)
        self.keyboard_frame.pack()
        self.buttons = {}
        for i, letter in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
            btn = tk.Button(self.keyboard_frame, text=letter, width=4, height=2,
                            command=lambda l=letter: self.guess_letter(l))
            btn.grid(row=i // 9, column=i % 9, padx=2, pady=2)
            self.buttons[letter] = btn

        btn_frame = tk.Frame(root)
        btn_frame.pack(pady=10)
        tk.Button(btn_frame, text="Hint", command=self.give_hint, bg="orange").grid(row=0, column=0, padx=5)
        tk.Button(btn_frame, text="Show Description", command=self.show_description, bg="green", fg="white").grid(row=0, column=1, padx=5)
        if role == "admin":
            tk.Button(btn_frame, text="Fetch New Word", command=self.add_new_word, bg="purple", fg="white").grid(row=0, column=2, padx=5)
        tk.Button(btn_frame, text="Restart", command=self.restart_game, bg="blue", fg="white").grid(row=0, column=3, padx=5)
        tk.Button(btn_frame, text="Exit", command=root.quit, bg="red", fg="white").grid(row=0, column=4, padx=5)
        tk.Button(btn_frame, text="Logout", command=self.logout, bg="brown", fg="white").grid(row=0, column=5, padx=5)

        self.reset_game()

    # -------------------- RESET GAME --------------------
    def reset_game(self):
        all_words = load_words_from_db()
        category = self.category_var.get().lower()
        category_words = {
            "animals": ["DOG","CAT","LION","ELEPHANT","HORSE","TIGER","GIRAFFE","ZEBRA"],
            "foods": ["PIZZA","APPLE","BREAD","BURGER","BANANA","ORANGE","SALAD","PASTA"],
            "vehicles": ["CAR","BUS","BICYCLE","MOTORCYCLE","TRUCK","SCOOTER","TRAIN","AIRPLANE"],
            "technical": ["ALGORITHM","VARIABLE","FUNCTION","LOOP","ARRAY","CLASS","OBJECT","STRING",
                          "BOOLEAN","DEBUGGING","COMPILER","FRAMEWORK","DATABASE","RECURSION","STACK"]
        }
        if category != "all":
            words_filtered = {w: d for w, d in all_words.items() if w in category_words.get(category, [])}
        else:
            words_filtered = all_words
        if not words_filtered:
            messagebox.showwarning("No Words", "No words in this category. Using all words.")
            words_filtered = all_words
        self.words = words_filtered
        self.word, self.description = random.choice(list(self.words.items()))
        self.guessed_letters = set()
        self.attempts = 6
        self.word_label.config(text="_ " * len(self.word))
        self.attempts_label.config(text=f"Attempts Left: {self.attempts}")
        for b in self.buttons.values():
            b.config(state=tk.NORMAL)

    def change_category(self, value):
        self.reset_game()

    def restart_game(self):
        self.current_score = 0
        self.current_score_label.config(text=f"Current Score: {self.current_score}")
        self.reset_game()

    def logout(self):
        self.root.destroy()
        root = tk.Tk()
        LoginPage(root)
        root.mainloop()

    def guess_letter(self, letter):
        self.buttons[letter].config(state=tk.DISABLED)
        if letter in self.word:
            self.guessed_letters.add(letter)
            shown = " ".join([l if l in self.guessed_letters else "_" for l in self.word])
            self.word_label.config(text=shown)
            if all(l in self.guessed_letters for l in self.word):
                round_score = self.attempts * 10
                self.current_score += round_score
                self.current_score_label.config(text=f"💰 Current Score: {self.current_score}")
                if self.current_score > self.high_score:
                    self.high_score = self.current_score
                    save_high_score_db(self.high_score, self.username)
                    self.high_score_label.config(text=f"🏆 High Score: {self.high_score}")
                messagebox.showinfo("You Win!", f"You guessed {self.word}!\nScore: {round_score}")
                self.reset_game()
        else:
            self.attempts -= 1
            self.attempts_label.config(text=f"Attempts Left: {self.attempts}")
            if self.attempts == 0:
                messagebox.showerror("Game Over", f"The word was: {self.word}\nHint: {self.description}")
                self.restart_game()

    def give_hint(self):
        unguessed = [l for l in self.word if l not in self.guessed_letters]
        if unguessed:
            hint = random.choice(unguessed)
            self.guessed_letters.add(hint)
            if hint in self.buttons:
                self.buttons[hint].config(state=tk.DISABLED)
            self.attempts -= 1
            self.update_display()

    def update_display(self):
        shown = " ".join([l if l in self.guessed_letters else "_" for l in self.word])
        self.word_label.config(text=shown)
        self.attempts_label.config(text=f"Attempts Left: {self.attempts}")

    def show_description(self):
        self.description_label.config(text=f"Hint: {self.description}")

    def add_new_word(self):
        w, m = fetch_word_from_api()
        if w:
            messagebox.showinfo("New Word", f"{w}: {m}")
            self.words = load_words_from_db()


# -------------------- LOGIN + SIGNUP --------------------
class LoginPage:
    def __init__(self, root):
        self.root = root
        self.root.title("Login Page")
        self.root.geometry("400x250")

        tk.Label(root, text="Username").pack(pady=5)
        self.username_entry = tk.Entry(root)
        self.username_entry.pack()

        tk.Label(root, text="Password").pack(pady=5)
        self.password_entry = tk.Entry(root, show="*")
        self.password_entry.pack()

        tk.Button(root, text="Login", command=self.login).pack(pady=10)
        tk.Button(root, text="Signup", command=self.open_signup_form).pack()

    def login(self):
        username = self.username_entry.get()
        password = self.password_entry.get()
        conn = sqlite3.connect(DB_FILE)
        cur = conn.cursor()
        cur.execute("SELECT role FROM users WHERE username=? AND password=?", (username, password))
        user = cur.fetchone()
        conn.close()
        if user:
            role = user[0]
            self.root.destroy()
            game_root = tk.Tk()
            HangmanGame(game_root, username, role)
            game_root.mainloop()
        else:
            messagebox.showerror("Error", "Invalid username or password.")

    def open_signup_form(self):
        signup_win = tk.Toplevel(self.root)
        signup_win.title("Signup")
        signup_win.geometry("400x250")

        tk.Label(signup_win, text="New Username").pack(pady=5)
        username_entry = tk.Entry(signup_win)
        username_entry.pack()

        tk.Label(signup_win, text="New Password").pack(pady=5)
        password_entry = tk.Entry(signup_win, show="*")
        password_entry.pack()

        def create_account():
            uname = username_entry.get()
            pwd = password_entry.get()
            if not uname or not pwd:
                messagebox.showerror("Error", "Please fill all fields")
                return
            conn = sqlite3.connect(DB_FILE)
            cur = conn.cursor()
            try:
                cur.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
                            (uname, pwd, "player"))
                conn.commit()
                messagebox.showinfo("Success", "Account created! Please login.")
                signup_win.destroy()
            except sqlite3.IntegrityError:
                messagebox.showerror("Error", "Username already exists.")
            conn.close()

        tk.Button(signup_win, text="Create Account", command=create_account).pack(pady=10)


# -------------------- MAIN --------------------
if __name__ == "__main__":
    initialize_db()
    root = tk.Tk()
    LoginPage(root)
    root.mainloop()
