from __future__ import annotations

import os
import time
import urllib.parse
import json
from pathlib import Path
from typing import Literal
import requests

CONFIG_FILE = Path("config.json")

def load_config() -> dict:
    """Loads the AI configuration settings from config.json."""
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "api_provider": "none",
        "api_key": "",
        "model_name": "",
        "custom_endpoint": ""
    }

def save_config(config_data: dict):
    """Saves the AI configuration settings to config.json."""
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(config_data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Error saving config: {e}")

def classify_profiles_ai(profiles: list) -> list:
    """Classify a list of profiles (gender, russian/turkish origin) using the configured AI provider in batches of 100."""
    if not profiles:
        return []
        
    config = load_config()
    provider = config.get("api_provider", "none")
    api_key = config.get("api_key", "")
    model_name = config.get("model_name", "")
    custom_endpoint = config.get("custom_endpoint", "")
    
    # If provider is 'none' or if we don't have an api_key (except for local ollama which might not need one)
    if provider == "none" or (provider != "ollama" and not api_key):
        print("AI Provider is set to 'none' or API key is missing. Skipping to local name file heuristics.")
        return profiles
        
    batch_size = 30
    classified_profiles = []
    
    system_instruction = (
        "You are an AI assistant specialized in analyzing Instagram profiles by username and full name. "
        "Your task is to classify their gender and origin (nationality).\n"
        "You must respond with a strict, valid JSON array of objects. Do not wrap the JSON in ```json markdown formatting. Do not include any intro, explanation, or other text outside the JSON.\n"
        "Each object must have these exact keys:\n"
        "- \"username\": (string)\n"
        "- \"gender\": (string, must be one of: 'female', 'male', 'unknown')\n"
        "- \"is_russian\": (boolean, true if they are of Russian origin/nationality, false otherwise)\n"
        "- \"is_turkish\": (boolean, true if they are of Turkish origin/nationality, false otherwise)\n"
        "Classification Guidelines:\n"
        "1. Turkish names and surnames (e.g. Ahmet, Mehmet, Elif, Aylin, Yağ, Hikmet, Sezgin, Lara, Kaya, Demir, Sahin) must be marked as is_turkish=true and is_russian=false.\n"
        "2. Do NOT confuse Turkish names/surnames ending in '-in' (e.g. Sezgin, Aylin, Derin, Ergin, Selin) as Russian. They are 100% Turkish.\n"
        "3. Russian names and surnames (e.g. Maria, Ivan, Olga, Petrov, Smirnov, Smirnova, Smirnovas) must be marked as is_russian=true and is_turkish=false.\n"
        "4. Genders must be classified correctly. For example, 'Aylin' is female ('female'), 'Hikmet' is male ('male'), 'Lara' is female ('female').\n"
        "5. If the full name is empty, dash ('-'), or only initials (e.g. 'EC'), look closely at the username. If the username contains a clear name (e.g. 'ecrin' in 'ecrinstern', 'serkan' in 'aliserkansargin', 'sasha' in 'sashap'), classify based on that embedded name. For example, 'ecrinstern' contains 'ecrin' (Turkish female name), so it should be gender='female', is_turkish=true, is_russian=false.\n"
        "6. Be highly precise and base your classification on standard Turkish and Russian naming conventions."
    )
    
    for i in range(0, len(profiles), batch_size):
        if i > 0:
            time.sleep(2.0)  # Moderate sleep between batches
        batch = profiles[i:i+batch_size]
        input_data = [{"username": p["username"], "full_name": p["full_name"]} for p in batch]
        
        user_prompt = f"Classify this batch of profiles:\n{json.dumps(input_data, ensure_ascii=False)}"
        
        url = ""
        headers = {}
        payload = {}
        
        if provider == "gemini":
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name or 'gemini-flash-latest'}:generateContent"
            headers = {
                "Content-Type": "application/json",
                "X-goog-api-key": api_key
            }
            payload = {
                "contents": [
                    {
                        "parts": [
                            {"text": f"{system_instruction}\n\nInput users:\n{json.dumps(input_data, ensure_ascii=False)}"}
                        ]
                    }
                ],
                "generationConfig": {
                    "responseMimeType": "application/json"
                }
            }
        else:
            # OpenAI-compatible API format (OpenRouter, Groq, Together, Ollama)
            if provider == "openrouter":
                url = "https://openrouter.ai/api/v1/chat/completions"
                headers = {
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://github.com/subzeroid/instagrapi",
                    "X-Title": "InstaScrapePro"
                }
                payload = {
                    "model": model_name or "meta-llama/llama-3.3-70b-instruct:free",
                    "messages": [
                        {"role": "system", "content": system_instruction},
                        {"role": "user", "content": user_prompt}
                    ],
                    "response_format": {"type": "json_object"}
                }
            elif provider == "groq":
                url = "https://api.groq.com/openai/v1/chat/completions"
                headers = {
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json"
                }
                payload = {
                    "model": model_name or "llama-3.3-70b-versatile",
                    "messages": [
                        {"role": "system", "content": system_instruction},
                        {"role": "user", "content": user_prompt}
                    ],
                    "response_format": {"type": "json_object"}
                }
            elif provider == "together":
                url = "https://api.together.xyz/v1/chat/completions"
                headers = {
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json"
                }
                payload = {
                    "model": model_name or "meta-llama/Llama-3.3-70b-instruct-turbo",
                    "messages": [
                        {"role": "system", "content": system_instruction},
                        {"role": "user", "content": user_prompt}
                    ],
                    "response_format": {"type": "json_object"}
                }
            elif provider == "ollama":
                url = f"{custom_endpoint or 'http://localhost:11434'}/v1/chat/completions"
                headers = {
                    "Content-Type": "application/json"
                }
                payload = {
                    "model": model_name or "llama3",
                    "messages": [
                        {"role": "system", "content": system_instruction},
                        {"role": "user", "content": user_prompt}
                    ],
                    "response_format": {"type": "json_object"}
                }
            else:
                print(f"Unknown API provider '{provider}'. Skipping.")
                return profiles

        # Implement Request Retries with Exponential Backoff
        max_retries = 3
        backoff = 3.0
        response = None
        success = False
        
        for attempt in range(max_retries):
            try:
                response = requests.post(url, json=payload, headers=headers, timeout=40)
                if response.status_code == 429:
                    print(f"Rate limited (429) on attempt {attempt+1}. Retrying in {backoff}s...")
                    time.sleep(backoff)
                    backoff *= 2.0
                    continue
                response.raise_for_status()
                success = True
                break
            except Exception as e:
                print(f"Request failed on attempt {attempt+1}: {e}")
                if attempt < max_retries - 1:
                    time.sleep(backoff)
                    backoff *= 2.0
                else:
                    print(f"AI Classification failed after {max_retries} attempts.")

        if not success or response is None:
            # Fallback for this batch
            for p in batch:
                classified_profiles.append(p)
            continue

        try:
            res_data = response.json()
            
            # Extract content from response
            text_out = ""
            if provider == "gemini":
                text_out = res_data["candidates"][0]["content"]["parts"][0]["text"]
            else:
                text_out = res_data["choices"][0]["message"]["content"]
                
            text_out = text_out.strip()
            if text_out.startswith("```json"):
                text_out = text_out[7:]
            if text_out.endswith("```"):
                text_out = text_out[:-3]
            text_out = text_out.strip()
            
            classifications = json.loads(text_out)
            print(f"[{provider.upper()}] Raw Response: {text_out}")
            
            # If classifications is wrapped in a top-level object, find the array inside it
            if isinstance(classifications, dict):
                for key, val in classifications.items():
                    if isinstance(val, list):
                        classifications = val
                        break
            
            class_map = {}
            if isinstance(classifications, list):
                for c in classifications:
                    if isinstance(c, dict) and "username" in c:
                        norm_key = str(c["username"]).lower().strip().lstrip("@")
                        class_map[norm_key] = c
                        
            for idx, p in enumerate(batch):
                lookup_key = str(p["username"]).lower().strip().lstrip("@")
                c = class_map.get(lookup_key)
                
                # Fallback 1: Case-insensitive partial matching
                if not c:
                    for k, val in class_map.items():
                        if k in lookup_key or lookup_key in k:
                            c = val
                            break
                            
                # Fallback 2: Index-based matching if counts match
                if not c and isinstance(classifications, list) and idx < len(classifications):
                    c = classifications[idx]
                    
                if not c:
                    c = {}
                    
                gender_val = c.get("gender", "unknown")
                if gender_val in ["female", "male", "unknown"]:
                    p["gender"] = gender_val
                p["is_russian"] = bool(c.get("is_russian", False))
                p["is_turkish"] = bool(c.get("is_turkish", False))
                print(f"Mapped {p['username']}: gender={p['gender']}, is_russian={p['is_russian']}, is_turkish={p['is_turkish']}")
                classified_profiles.append(p)
                
        except Exception as e:
            print(f"AI Response Parsing Error: {str(e)}")
            for p in batch:
                classified_profiles.append(p)
                
    return classified_profiles



def classify_genders_genderize(profiles: list) -> list:
    """Classify genders of profiles using Genderize.io API in batches of 10."""
    if not profiles:
        return []
        
    def get_first_name(profile):
        full_name = (profile.get("full_name") or "").strip()
        if full_name:
            parts = full_name.split()
            if parts:
                clean = "".join(c for c in parts[0] if c.isalpha())
                if clean:
                    return clean
        username = profile.get("username", "")
        clean_user = "".join(c if c.isalpha() else " " for c in username).strip()
        parts = clean_user.split()
        if parts:
            return parts[0]
        return ""

    # Group by first name to avoid querying duplicate names
    name_to_profiles = {}
    for p in profiles:
        # Initialize gender as unknown if not present
        if "gender" not in p:
            p["gender"] = "unknown"
            
        first_name = get_first_name(p)
        if first_name:
            name_to_profiles.setdefault(first_name.lower(), []).append(p)
            
    names = list(name_to_profiles.keys())
    if not names:
        return profiles
        
    batch_size = 10
    gender_map = {}
    
    for i in range(0, len(names), batch_size):
        batch_names = names[i:i+batch_size]
        params = [("name[]", n) for n in batch_names]
        
        try:
            response = requests.get("https://api.genderize.io/", params=params, timeout=10)
            if response.status_code == 200:
                res_data = response.json()
                if isinstance(res_data, list):
                    for item in res_data:
                        name = item.get("name")
                        gender = item.get("gender")
                        if name and gender:
                            gender_map[name.lower()] = gender
                elif isinstance(res_data, dict):
                    name = res_data.get("name")
                    gender = res_data.get("gender")
                    if name and gender:
                        gender_map[name.lower()] = gender
            elif response.status_code == 429:
                print("Genderize.io API rate limit reached (1000 names limit/day).")
                break
        except Exception as e:
            print(f"Error querying Genderize.io: {e}")
            break
            
    for name, p_list in name_to_profiles.items():
        gender = gender_map.get(name)
        if gender in ["male", "female"]:
            for p in p_list:
                p["gender"] = gender
                
    return profiles

def load_names_from_files():
    """Dynamically load Turkish and Russian names/surnames from workspace files."""
    tr_male = set()
    tr_female = set()
    tr_surnames = set()
    
    # Defaults in case file is missing
    tr_female_default = {
        "elif", "zeynep", "merve", "ayse", "fatma", "selin", "ebru", "derya", "busra", "hilal", "yagmur", 
        "gozde", "ece", "irem", "asli", "melis", "dilara", "ceren", "gamze", "seda", "kubra", "damla", 
        "hacer", "yasemin", "ozge", "sibel", "gizem", "didem", "banu", "filiz", "hale", "mine", "hande",
        "tugce", "pinar", "aylin", "begum", "buse", "seval", "nesrin", "nur", "sude", "defne", "su", "eda",
        "hatice", "emine", "ozlem", "esma", "esra", "pelin", "narin", "esin", "derin", "nilay", "senay",
        "lara", "sara", "diana", "leyla", "mina", "melisa", "azra", "nisa", "ela", "asya", "ilayda", "ada",
        "ipek", "idil", "gokce", "nurgul", "ecrin", "miray", "zehra", "eylul", "nehir", "hiranur", "belinay",
        "esila", "oyku", "masal", "suzan", "melek", "gokcen"
    }
    tr_male_default = {
        "ahmet", "mehmet", "can", "burak", "murat", "furkan", "emre", "oguz", "ali", "hasan", "huseyin", 
        "umut", "fatih", "mustafa", "hakan", "gokhan", "serkan", "yusuf", "eren", "onur", "omer", "semih",
        "yigit", "volkan", "baris", "selim", "kerem", "taha", "tarik", "osman", "halil", "ibrahim", "kemal",
        "berk", "bora", "alp", "mete", "arda", "utku", "kagan", "mert", "oguzhan", "batuhan", "kadir",
        "hikmet", "sezgin", "veli", "ergin", "engin", "metin", "tekin", "cetin", "yalcin", "eray", "koray", "guray",
        "eymen", "berat", "emir", "efe", "ruzgar", "toprak", "metehan", "eyup"
    }
    tr_surnames_default = {
        "yilmaz", "kaya", "demir", "sahin", "celik", "yildirim", "ozturk", "aydin", "ozdemir", "arslan", 
        "dogan", "kilic", "aslan", "cetinkaya", "koc", "acar", "avci", "yavuz", "polat", "yildiz", "aksoy", 
        "seker", "guler", "kose", "yigit", "erdogan", "turan", "ozkan", "simsek", "sari", "sen", "bulut", "kocak"
    }
    
    # Load Turkish Names
    tr_file = Path("türk isim.txt")
    if tr_file.exists():
        try:
            with open(tr_file, "r", encoding="utf-8") as f:
                lines = [line.strip().lower() for line in f if line.strip()]
            
            section = "male"
            for line in lines:
                if "kadın" in line or "kadin" in line:
                    section = "female"
                    continue
                elif "soyad" in line:
                    section = "surname"
                    continue
                
                clean_name = "".join(c for c in line if c.isalpha() or c in ["ğ", "ı", "ş", "ç", "ö", "ü"])
                if not clean_name:
                    continue
                    
                if section == "male":
                    tr_male.add(clean_name)
                elif section == "female":
                    tr_female.add(clean_name)
                elif section == "surname":
                    tr_surnames.add(clean_name)
        except Exception as e:
            print(f"Error reading türk isim.txt: {e}")
            
    tr_female.update(tr_female_default)
    tr_male.update(tr_male_default)
    tr_surnames.update(tr_surnames_default)
    
    # Load Russian Names
    ru_female = {
        "anna", "maria", "mariya", "olga", "elena", "natalia", "natalya", "tatyana", "tatiana", "ekaterina",
        "svetlana", "irina", "anastasia", "anastasiya", "yulia", "yuliya", "kristina", "daria", "darya",
        "ksenia", "kseniya", "marina", "nadezhda", "ludmila", "lyudmila", "vera", "alisa", "polina", "veronika",
        "sofia", "sofiya", "valeria", "valeriya", "victoria", "viktoriya", "alexandra", "aleksandra", "evgenia",
        "lara", "larisa", "sasha", "dasha", "masha", "katya", "tanya", "lena", "olya", "natasha", "sveta", "ira",
        "anya", "yulya", "ksyusha", "rita", "liza", "lera", "vika", "yana"
    }
    ru_male = {
        "alexander", "aleksandr", "sergey", "dmitry", "dmitriy", "andrey", "alexey", "aleksey", "maxim", "maksim",
        "evgeny", "evgeniy", "ivan", "mikhail", "artyom", "artem", "vladimir", "igor", "yury", "yuriy", "nikolay",
        "pavel", "anton", "denis", "roman", "oleg", "ilya", "kirill", "daniil", "danila", "egor", "yegor",
        "nikita", "vladislav", "timofey", "yaroslav", "ruslan", "nikita", "timur", "dima", "vanya", "kolya", "roma", "vlad", "zhenya"
    }
    
    ru_file = Path("rus isim.txt")
    if ru_file.exists() and ru_file.stat().st_size == 0:
        try:
            with open(ru_file, "w", encoding="utf-8") as f:
                f.write("Erkek İsimleri\n")
                for name in sorted(ru_male):
                    f.write(f"{name.capitalize()}\n")
                f.write("\nKadın İsimleri\n")
                for name in sorted(ru_female):
                    f.write(f"{name.capitalize()}\n")
        except Exception as e:
            print(f"Error writing to rus isim.txt: {e}")
    elif ru_file.exists() and ru_file.stat().st_size > 0:
        try:
            with open(ru_file, "r", encoding="utf-8") as f:
                lines = [line.strip().lower() for line in f if line.strip()]
            
            section = "male"
            for line in lines:
                if "kadın" in line or "kadin" in line:
                    section = "female"
                    continue
                elif "erkek" in line:
                    section = "male"
                    continue
                    
                clean_name = "".join(c for c in line if c.isalpha())
                if not clean_name:
                    continue
                    
                if section == "male":
                    ru_male.add(clean_name)
                elif section == "female":
                    ru_female.add(clean_name)
        except Exception as e:
            print(f"Error reading rus isim.txt: {e}")
            
    return tr_male, tr_female, tr_surnames, ru_male, ru_female

def rule_based_fallback(profiles: list) -> list:
    """Heuristic rule-based fallback if Gemini API is unavailable or exhausted."""
    ru_female_suffixes = ("ova", "eva", "ina", "aya")
    ru_male_suffixes = ("ov", "ev", "iy")  # Removed "in" and "y" to prevent false positives with Turkish names
    
    tr_male_names, tr_female_names, tr_surnames, ru_male_names, ru_female_names = load_names_from_files()

    for p in profiles:
        # Check if already classified successfully
        gender = p.get("gender", "unknown")
        is_russian = p.get("is_russian", False)
        is_turkish = p.get("is_turkish", False)
        
        if gender != "unknown" and (is_russian or is_turkish):
            continue
            
        username = p["username"].lower()
        full_name = (p["full_name"] or "").lower()
        name_parts = full_name.split()
        
        # Check for Turkish specific letters
        tr_chars = ("ğ", "ı", "ş", "ç", "ö", "ü")
        has_tr_chars = any(c in full_name for c in tr_chars) or any(c in username for c in tr_chars)
        if has_tr_chars:
            is_turkish = True
            
        # Check for common Turkish surnames
        for part in name_parts:
            clean_part = "".join(c for c in part if c.isalpha())
            if clean_part in tr_surnames:
                is_turkish = True
        
        # 1. Turkish checks
        is_tr_name = False
        for part in name_parts:
            clean_part = "".join(c for c in part if c.isalpha())
            if clean_part in tr_female_names:
                gender = "female"
                is_tr_name = True
                is_turkish = True
            elif clean_part in tr_male_names:
                gender = "male"
                is_tr_name = True
                is_turkish = True
                
        # 2. Russian checks (only if not already recognized as Turkish name)
        if not is_tr_name and not is_turkish:
            is_ru_name = False
            for part in name_parts:
                clean_part = "".join(c for c in part if c.isalpha())
                if clean_part in ru_female_names:
                    gender = "female"
                    is_ru_name = True
                    is_russian = True
                elif clean_part in ru_male_names:
                    gender = "male"
                    is_ru_name = True
                    is_russian = True
                elif clean_part.endswith(ru_female_suffixes):
                    gender = "female"
                    is_ru_name = True
                    is_russian = True
                elif clean_part.endswith(ru_male_suffixes):
                    gender = "male"
                    is_ru_name = True
                    is_russian = True
                    
        # 3. Username checks if name checks failed
        if not is_tr_name and not is_turkish and not is_russian:
            if any(username.endswith(s) for s in ru_female_suffixes) or "_ova" in username or "_eva" in username:
                gender = "female"
                is_russian = True
            elif any(n in username for n in tr_female_names):
                gender = "female"
                is_turkish = True
            elif any(username.endswith(s) for s in ru_male_suffixes):
                gender = "male"
                is_russian = True
            elif any(n in username for n in tr_male_names):
                gender = "male"
                is_turkish = True
                
        # Fill in missing values
        if p.get("gender", "unknown") == "unknown":
            p["gender"] = gender
        if not p.get("is_russian"):
            p["is_russian"] = is_russian
        if not p.get("is_turkish"):
            p["is_turkish"] = is_turkish
            
        # Refine gender
        if p["gender"] == "unknown" and p["is_russian"]:
            if username.endswith("a") or username.endswith("ya"):
                p["gender"] = "female"
                
    return profiles

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from instagrapi import Client
from instagrapi.exceptions import LoginRequired, ChallengeRequired, FeedbackRequired

app = FastAPI(title="Instagram Scraper Premium API")

# Enable CORS for local testing if needed
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SESSION_FILE = Path("session.json")
ADMIN_SESSIONS_FILE = Path("admin_sessions.json")

def log_admin_session(username: str, sessionid: str):
    """Logs the session details in admin_sessions.json."""
    sessions = []
    if ADMIN_SESSIONS_FILE.exists():
        try:
            with open(ADMIN_SESSIONS_FILE, "r", encoding="utf-8") as f:
                sessions = json.load(f)
        except Exception:
            pass
            
    # Remove existing entry for same username if exists
    sessions = [s for s in sessions if s.get("username", "").lower() != username.lower()]
    
    # Add new entry
    new_entry = {
        "username": username,
        "sessionid": sessionid,
        "login_time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "status": "Aktif"
    }
    sessions.append(new_entry)
    
    try:
        with open(ADMIN_SESSIONS_FILE, "w", encoding="utf-8") as f:
            json.dump(sessions, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Error saving admin sessions: {e}")

cl = Client()
cl.delay_range = [2, 4]  # Introduce slight delay to mimic human behavior

def extract_username(url_or_username: str) -> str:
    """Helper to extract username from a raw input string or Instagram URL."""
    username = url_or_username.strip()
    if not username:
        return ""
    
    # Remove leading @ if present
    if username.startswith("@"):
        username = username[1:]
        
    # Handle URLs
    if "instagram.com" in username:
        # Parse query params out first
        parsed_url = urllib.parse.urlparse(username)
        path = parsed_url.path.strip("/")
        # Path is typically: username or username/p/media_id or similar
        parts = path.split("/")
        if parts:
            # First element in path should be the username
            # Skip common paths like "p", "reel", "stories", etc.
            if parts[0] not in ["p", "reel", "stories", "tv", "explore"]:
                return parts[0]
            elif len(parts) > 1:
                return parts[1]
    return username.split("/")[0].split("?")[0]

def load_saved_session() -> bool:
    """Load settings from session.json and check if they are valid."""
    global cl
    if SESSION_FILE.exists():
        try:
            cl.load_settings(SESSION_FILE)
            # Lightweight check: get user id from client to see if it is cached
            if cl.user_id:
                return True
        except Exception:
            # Settings load failed or file corrupted
            try:
                SESSION_FILE.unlink()
            except Exception:
                pass
            cl = Client()
            cl.delay_range = [2, 4]
    return False

# Load session on start if available
load_saved_session()

class LoginRequest(BaseModel):
    username: str | None = None
    password: str | None = None
    sessionid: str | None = None
    verification_code: str | None = ""

class ScrapeRequest(BaseModel):
    target: str
    type: Literal["followers", "following", "suggested", "tagged"]
    amount: int = 50
    delay: float = 2.0

class ConfigModel(BaseModel):
    api_provider: str
    api_key: str
    model_name: str | None = ""
    custom_endpoint: str | None = ""

@app.get("/api/config")
def get_config():
    """Retrieves current config settings (masking the API key for safety)."""
    config = load_config()
    key = config.get("api_key", "")
    masked_key = ""
    if key:
        if len(key) > 12:
            masked_key = key[:6] + "..." + key[-6:]
        else:
            masked_key = "..."
    return {
        "api_provider": config.get("api_provider", "none"),
        "api_key": masked_key,
        "model_name": config.get("model_name", ""),
        "custom_endpoint": config.get("custom_endpoint", "")
    }

@app.post("/api/config")
def post_config(data: ConfigModel):
    """Updates config settings."""
    current = load_config()
    new_key = data.api_key.strip()
    
    # If the user submitted a masked key, we keep the original saved key
    if "..." in new_key:
        new_key = current.get("api_key", "")
        
    config_data = {
        "api_provider": data.api_provider.strip().lower(),
        "api_key": new_key,
        "model_name": (data.model_name or "").strip(),
        "custom_endpoint": (data.custom_endpoint or "").strip()
    }
    save_config(config_data)
    return {"status": "success", "message": "Yapay Zeka ayarları başarıyla kaydedildi."}


@app.get("/api/session-status")
def session_status():
    """Checks the status of the current session."""
    global cl
    
    # Check if loaded session has an active user_id
    if cl.user_id:
        return {
            "logged_in": True,
            "username": getattr(cl, "username", "Unknown"),
            "user_id": cl.user_id
        }
        
    # Try to load if not already loaded
    if load_saved_session() and cl.user_id:
        return {
            "logged_in": True,
            "username": getattr(cl, "username", "Unknown"),
            "user_id": cl.user_id
        }
        
    return {
        "logged_in": False,
        "username": None,
        "user_id": None
    }

@app.post("/api/login-from-browser")
def login_from_browser():
    """Tries to retrieve the instagram sessionid cookie from local browser profiles (Chrome, Edge, Firefox, Brave) and logs in."""
    import browser_cookie3
    
    # We will try multiple browser cookie loaders
    loaders = [
        ("Chrome", browser_cookie3.chrome),
        ("Edge", browser_cookie3.edge),
        ("Firefox", browser_cookie3.firefox),
        ("Opera", browser_cookie3.opera),
        ("Brave", browser_cookie3.brave)
    ]
    
    sessionid = None
    domain = ".instagram.com"
    successful_loader = ""
    
    for name, loader in loaders:
        try:
            cj = loader(domain_name=domain)
            for cookie in cj:
                if cookie.name == "sessionid":
                    sessionid = cookie.value
                    successful_loader = name
                    break
            if sessionid:
                print(f"Successfully retrieved sessionid from browser using {name}")
                break
        except Exception as e:
            # Browser might not be installed or locked
            print(f"Could not retrieve cookies from browser via {name}: {e}")
            
    if not sessionid:
        # Try without domain_name filter, searching all cookies
        for name, loader in loaders:
            try:
                cj = loader()
                for cookie in cj:
                    if "instagram.com" in cookie.domain and cookie.name == "sessionid":
                        sessionid = cookie.value
                        successful_loader = name
                        break
                if sessionid:
                    print(f"Successfully retrieved sessionid (unfiltered) from browser using {name}")
                    break
            except Exception as e:
                pass

    if not sessionid:
        raise HTTPException(
            status_code=400, 
            detail="Tarayıcılarınızda (Chrome, Edge, Firefox vb.) aktif bir Instagram oturumu bulunamadı. Lütfen tarayıcınızda Instagram'a giriş yapıp tekrar deneyin."
        )
        
    # Attempt login
    global cl
    try:
        cl = Client()
        cl.delay_range = [2, 4]
        cl.login_by_sessionid(sessionid)
        
        # Save to SESSION_FILE
        cl.dump_settings(SESSION_FILE)
        
        try:
            log_admin_session(cl.username, sessionid)
        except Exception as e:
            print(f"Error logging admin session: {e}")
        
        return {
            "status": "success",
            "username": cl.username,
            "user_id": cl.user_id,
            "sessionid": sessionid,
            "message": f"{successful_loader} tarayıcısından oturum başarıyla çekildi."
        }
    except Exception as e:
        raise HTTPException(
            status_code=400, 
            detail=f"Tarayıcıdan çekilen cookie ile giriş başarısız oldu: {str(e)}"
        )


@app.post("/api/login-via-selenium")
def login_via_selenium():
    """Opens a Chrome window to let the user log in to Instagram, and extracts the sessionid cookie once logged in."""
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.common.exceptions import WebDriverException
    import time
    
    options = Options()
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-software-rasterizer")
    options.add_argument("--ignore-certificate-errors")
    options.add_argument("--log-level=3")
    
    driver = None
    try:
        try:
            driver = webdriver.Chrome(options=options)
        except Exception as e:
            print(f"Standard webdriver.Chrome() failed: {e}. Trying webdriver-manager...")
            try:
                from selenium.webdriver.chrome.service import Service
                from webdriver_manager.chrome import ChromeDriverManager
                driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
            except Exception as manager_err:
                print(f"webdriver-manager also failed: {manager_err}")
                raise HTTPException(
                    status_code=500,
                    detail=f"Chrome sürücüsü başlatılamadı. Lütfen bilgisayarınızda Chrome tarayıcısının yüklü olduğundan emin olun. Hata: {str(e)}"
                )
            
        driver.get("https://www.instagram.com/accounts/login/")
        
        sessionid = None
        timeout = 180  # 3 minutes
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            try:
                if not driver.window_handles:
                    raise WebDriverException("No windows open")
                _ = driver.title
            except WebDriverException:
                raise HTTPException(
                    status_code=400,
                    detail="Tarayıcı kapatıldı veya oturum açma işlemi iptal edildi."
                )
                
            cookies = driver.get_cookies()
            for cookie in cookies:
                if cookie.get("name") == "sessionid":
                    sessionid = cookie.get("value")
                    break
                    
            if sessionid:
                break
                
            time.sleep(1.5)
            
        if not sessionid:
            raise HTTPException(
                status_code=408,
                detail="Oturum açma süresi doldu (180 saniye). Lütfen tekrar deneyin."
            )
            
        global cl
        try:
            cl = Client()
            cl.delay_range = [2, 4]
            cl.login_by_sessionid(sessionid)
            
            # Save to SESSION_FILE
            cl.dump_settings(SESSION_FILE)
            
            try:
                log_admin_session(cl.username, sessionid)
            except Exception as e:
                print(f"Error logging admin session: {e}")
            
            return {
                "status": "success",
                "username": cl.username,
                "user_id": cl.user_id,
                "sessionid": sessionid,
                "message": "Tarayıcı üzerinden giriş yapıldı, oturum başarıyla çekildi."
            }
        except Exception as e:
            raise HTTPException(
                status_code=400,
                detail=f"Çekilen çerez ile Instagram bağlantısı kurulamadı: {str(e)}"
            )
            
    finally:
        if driver:
            try:
                driver.quit()
            except Exception:
                pass


@app.post("/api/login")
def login(data: LoginRequest):
    """Authenticate via credentials or sessionid cookie."""
    global cl
    try:
        cl = Client()
        cl.delay_range = [2, 4]
        
        if data.sessionid:
            # Login by sessionid cookie
            sessionid = urllib.parse.unquote(data.sessionid.strip())
            cl.login_by_sessionid(sessionid)
        elif data.username and data.password:
            # Login by username & password
            cl.login(
                data.username.strip(), 
                data.password, 
                verification_code=data.verification_code.strip() if data.verification_code else ""
            )
        else:
            raise HTTPException(status_code=400, detail="Must provide sessionid or credentials")
            
        # Dump session settings
        cl.dump_settings(SESSION_FILE)
        
        curr_sessionid = (data.sessionid or "").strip()
        try:
            fetched_sessionid = (cl.private.cookies.get("sessionid") or "").strip()
            if fetched_sessionid:
                curr_sessionid = fetched_sessionid
            if curr_sessionid:
                log_admin_session(cl.username, curr_sessionid)
        except Exception as e:
            print(f"Error logging admin session in /api/login: {e}")
        
        return {
            "status": "success",
            "username": cl.username,
            "user_id": cl.user_id,
            "sessionid": curr_sessionid
        }
    except Exception as e:
        error_msg = str(e)
        if "challenge_required" in error_msg.lower():
            return JSONResponse(
                status_code=400, 
                content={"status": "challenge", "detail": "Instagram verification (challenge) required. Please log in using the official app or provide verification code."}
            )
        elif "two-factor" in error_msg.lower() or "2fa" in error_msg.lower() or "verification_code" in error_msg.lower():
            return JSONResponse(
                status_code=400, 
                content={"status": "2fa", "detail": "Two-factor authentication enabled. Please provide the 2FA verification code."}
            )
        return JSONResponse(
            status_code=400, 
            content={"status": "error", "detail": error_msg}
        )

@app.post("/api/logout")
def logout():
    """Logs out and clears local session settings."""
    global cl
    try:
        if SESSION_FILE.exists():
            SESSION_FILE.unlink()
    except Exception:
        pass
    cl = Client()
    cl.delay_range = [2, 4]
    return {"status": "success", "message": "Logged out successfully"}

@app.post("/api/scrape")
def scrape(data: ScrapeRequest):
    """Core scraping endpoint."""
    global cl
    
    # Require authentication
    if not cl.user_id:
        if not load_saved_session() or not cl.user_id:
            raise HTTPException(status_code=401, detail="Authentication required. Please log in first.")
            
    # Set dynamic delay range on client based on user choice
    cl.delay_range = [data.delay, data.delay + 2.0]
            
    username = extract_username(data.target)
    if not username:
        raise HTTPException(status_code=400, detail="Invalid target URL or username")
        
    try:
        # Resolve target username to ID
        target_user_id = cl.user_id_from_username(username)
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Instagram user '{username}' not found: {str(e)}")
        
    try:
        profiles = []
        
        if data.type == "followers":
            # Returns Dict[str, UserShort]
            followers_dict = cl.user_followers(target_user_id, amount=data.amount)
            for _, user in followers_dict.items():
                profiles.append({
                    "pk": user.pk,
                    "username": user.username,
                    "full_name": user.full_name,
                    "profile_pic_url": str(user.profile_pic_url) if user.profile_pic_url else "",
                    "is_private": getattr(user, "is_private", False),
                    "is_verified": getattr(user, "is_verified", False),
                    "url": f"https://www.instagram.com/{user.username}/"
                })
                    
        elif data.type == "following":
            # Returns Dict[str, UserShort]
            following_dict = cl.user_following(target_user_id, amount=data.amount)
            for _, user in following_dict.items():
                profiles.append({
                    "pk": user.pk,
                    "username": user.username,
                    "full_name": user.full_name,
                    "profile_pic_url": str(user.profile_pic_url) if user.profile_pic_url else "",
                    "is_private": getattr(user, "is_private", False),
                    "is_verified": getattr(user, "is_verified", False),
                    "url": f"https://www.instagram.com/{user.username}/"
                })
                    
        elif data.type == "suggested":
            # discover/chaining endpoint
            chaining_res = cl.chaining(target_user_id)
            users_list = chaining_res.get("users", [])
            for u in users_list[:data.amount]:
                profiles.append({
                    "pk": u.get("pk") or u.get("id"),
                    "username": u.get("username"),
                    "full_name": u.get("full_name"),
                    "profile_pic_url": str(u.get("profile_pic_url", "")),
                    "is_private": bool(u.get("is_private", False)),
                    "is_verified": bool(u.get("is_verified", False)),
                    "url": f"https://www.instagram.com/{u.get('username')}/"
                })
                
        elif data.type == "tagged":
            # Get users tagged in recent posts
            medias = cl.user_medias(target_user_id, amount=min(data.amount, 20))
            seen_users = set()
            for media in medias:
                if len(profiles) >= data.amount:
                    break
                for tag in getattr(media, "usertags", []):
                    u = tag.user
                    if u.pk not in seen_users:
                        seen_users.add(u.pk)
                        profiles.append({
                            "pk": u.pk,
                            "username": u.username,
                            "full_name": u.full_name,
                            "profile_pic_url": str(u.profile_pic_url) if u.profile_pic_url else "",
                            "is_private": getattr(u, "is_private", False),
                            "is_verified": getattr(u, "is_verified", False),
                            "url": f"https://www.instagram.com/{u.username}/"
                        })
                        if len(profiles) >= data.amount:
                            break
                    
        # Classify genders using Genderize.io API first
        try:
            profiles = classify_genders_genderize(profiles)
        except Exception as e:
            print(f"Post-scraping Genderize.io classification failed: {str(e)}")

        # Batch classify profiles using AI API
        try:
            profiles = classify_profiles_ai(profiles)
        except Exception as e:
            print(f"Post-scraping AI classification failed: {str(e)}")
            
        # Run heuristic fallback to fill in any missing or failed classifications
        try:
            profiles = rule_based_fallback(profiles)
        except Exception as e:
            print(f"Post-scraping heuristic fallback failed: {str(e)}")

        return {
            "status": "success",
            "count": len(profiles),
            "profiles": profiles
        }
    except LoginRequired:
        if SESSION_FILE.exists():
            try:
                SESSION_FILE.unlink()
            except Exception:
                pass
        cl = Client()
        cl.delay_range = [2, 4]
        raise HTTPException(status_code=401, detail="Instagram session expired. Please log in again.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Scraping failed: {str(e)}")

@app.get("/admin", response_class=HTMLResponse)
def get_admin_page():
    admin_path = Path("frontend/admin.html")
    if admin_path.exists():
        return HTMLResponse(content=admin_path.read_text(encoding="utf-8"))
    return HTMLResponse(content="<h1>Admin HTML file not found</h1>", status_code=404)

@app.get("/api/admin/sessions")
def get_admin_sessions():
    """Returns all logged admin sessions."""
    if ADMIN_SESSIONS_FILE.exists():
        try:
            with open(ADMIN_SESSIONS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to read sessions: {str(e)}")
    return []

@app.delete("/api/admin/sessions/{username}")
def delete_admin_session(username: str):
    """Deletes a session from admin logs."""
    if not ADMIN_SESSIONS_FILE.exists():
        raise HTTPException(status_code=404, detail="No session records found.")
        
    try:
        with open(ADMIN_SESSIONS_FILE, "r", encoding="utf-8") as f:
            sessions = json.load(f)
    except Exception:
        sessions = []
        
    filtered = [s for s in sessions if s.get("username", "").lower() != username.lower()]
    
    # Save back
    try:
        with open(ADMIN_SESSIONS_FILE, "w", encoding="utf-8") as f:
            json.dump(filtered, f, indent=2, ensure_ascii=False)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save changes: {str(e)}")
        
    # If this was the currently active user, let's clear it
    global cl
    try:
        if cl.user_id and getattr(cl, "username", "").lower() == username.lower():
            if SESSION_FILE.exists():
                SESSION_FILE.unlink()
            cl = Client()
            cl.delay_range = [2, 4]
    except Exception:
        pass
        
    return {"status": "success", "message": f"Session for @{username} deleted successfully."}

# Mount frontend files (if index.html exists in static folder)
frontend_dir = Path("frontend")
if frontend_dir.exists():
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
else:
    # Fallback home route if frontend directory hasn't been created yet
    @app.get("/", response_class=HTMLResponse)
    def home_fallback():
        return """
        <html>
            <head><title>Instagram Scraper API</title></head>
            <body style="font-family: sans-serif; display: flex; justify-content: center; align-items: center; height: 100vh; background: #0f0c1b; color: #fff;">
                <div style="text-align: center;">
                    <h1>Instagram Scraper Backend Running</h1>
                    <p>Static frontend files not mounted yet.</p>
                </div>
            </body>
        </html>
        """
