import os
import re
import sys
import requests
from typing import Dict, List, Set, Optional
from collections import defaultdict

# ==========================================
# Configuration & Constants
# ==========================================
GITHUB_USERNAME: str = os.getenv("GITHUB_USERNAME", "TUSHAR91316")
GITHUB_TOKEN: Optional[str] = os.getenv("GITHUB_TOKEN")
README_PATH: str = "README.md"
API_URL: str = "https://api.github.com/users/{}/repos"

# Skills that should always appear, even if no public repo is tagged with them
# (e.g. work that lives in private repos or store-only apps).
ALWAYS_INCLUDE: Set[str] = {"flutter", "android", "linux", "git", "postgresql", "tensorflow", "scikit-learn", "streamlit"}

# Pre-compile regex for performance
MARKER_PATTERN = re.compile(
    r"(<!-- TECH-STACK:START -->)(.*?)(<!-- TECH-STACK:END -->)",
    re.DOTALL
)

CATEGORIES: Dict[str, Set[str]] = {
    "Languages": {
        "python", "c++", "c", "c#", "javascript", "typescript", "dart", "java", "kotlin", "swift", "go", "golang", "rust"
    },
    "Frontend & Mobile": {
        "flutter", "android", "android-app", "react", "tailwindcss", "html", "css", "vue", "angular", "next.js", "nextjs", "bootstrap", "material-ui"
    },
    "Backend & Cloud": {
        "firebase", "docker", "docker-container", "nginx", "redis", "django", "flask", "fastapi", "node", "express", "aws", "gcp", "azure", "mongodb", "postgresql", "mysql", "vercel"
    },
    "AI & Machine Learning": {
        "tensorflow", "pytorch", "scikit-learn", "llm", "ai-agent", "pydantic-ai", "openrouter", "streamlit"
    },
    "Systems & Security": {
        "linux", "git", "kali", "wireshark", "metasploit", "bash", "shell", "powershell", "nmap", "burp suite", "vpn", "onion-routing", "p2p", "dht", "fault-tolerance"
    }
}

DISPLAY_NAMES: Dict[str, str] = {
    "c++": "C++",
    "c#": "C#",
    "pydantic-ai": "Pydantic AI",
    "llm": "LLMs",
    "ai-agent": "AI Agents",
    "onion-routing": "Onion Routing",
    "openrouter": "OpenRouter",
    "scikit-learn": "scikit-learn",
    "nextjs": "Next.js",
    "next.js": "Next.js",
    "docker-container": "Docker",
    "fault-tolerance": "Fault Tolerance",
    "p2p": "P2P",
    "dht": "Kademlia DHT",
    "android-app": "Android",
    "golang": "Go",
    "javascript": "JavaScript",
    "typescript": "TypeScript",
    "fastapi": "FastAPI",
    "postgresql": "PostgreSQL",
    "mysql": "MySQL",
    "mongodb": "MongoDB",
    "node": "Node.js",
    "express": "Express.js",
    "vue": "Vue.js",
    "tailwindcss": "Tailwind CSS",
    "html": "HTML",
    "css": "CSS",
    "aws": "AWS",
    "gcp": "GCP",
    "tensorflow": "TensorFlow",
    "pytorch": "PyTorch",
    "powershell": "PowerShell",
    "kali": "Kali Linux",
    "vpn": "VPN"
}

class TechStackUpdater:
    def __init__(self, username: str, token: Optional[str] = None):
        self.username = username
        self.token = token
        # O(1) Optimization: Pre-compute reverse mapping for instant lookups
        self.keyword_to_category: Dict[str, str] = {
            keyword: category
            for category, keywords in CATEGORIES.items()
            for keyword in keywords
        }

    def fetch_repos(self) -> List[Dict]:
        """Fetch all public repositories for the user with robust error handling."""
        headers: Dict[str, str] = {"Accept": "application/vnd.github.v3+json"}
        if self.token:
            headers["Authorization"] = f"token {self.token}"
        
        repos: List[Dict] = []
        page: int = 1
        
        print(f"Fetching repositories for {self.username}...")
        
        with requests.Session() as session:
            session.headers.update(headers)
            while True:
                url = f"{API_URL.format(self.username)}?per_page=100&page={page}"
                try:
                    response = session.get(url, timeout=10)
                    response.raise_for_status()
                    
                    data = response.json()
                    if not data:
                        break  # No more pages
                        
                    repos.extend(data)
                    page += 1
                except requests.exceptions.HTTPError as e:
                    print(f"HTTP Error fetching repos: {e.response.status_code} - {e.response.text}", file=sys.stderr)
                    break
                except requests.exceptions.RequestException as e:
                    print(f"Network error while fetching repos: {e}", file=sys.stderr)
                    break
                    
        print(f"Found {len(repos)} repositories.")
        return repos

    def extract_technologies(self, repos: List[Dict]) -> Set[str]:
        """Scan repositories for languages and topics."""
        detected_tech: Set[str] = set()
        
        for repo in repos:
            language = repo.get("language")
            if language:
                detected_tech.add(language.lower())
            
            topics = repo.get("topics", [])
            for topic in topics:
                detected_tech.add(topic.lower())
                
        print(f"Detected {len(detected_tech)} unique technologies/topics.")
        return detected_tech

    def categorize_tech(self, detected_tech: Set[str]) -> Dict[str, List[str]]:
        """Sort detected technologies into categories using O(1) lookup."""
        categorized: Dict[str, List[str]] = defaultdict(list)
        
        for tech in detected_tech:
            # O(1) instant lookup
            category = self.keyword_to_category.get(tech)
            if category:
                categorized[category].append(tech)
                
        # Sort internal lists and return standard dict
        return {cat: sorted(items) for cat, items in categorized.items()}

    def generate_markdown(self, categorized_tech: Dict[str, List[str]]) -> str:
        """Generate the markdown table payload."""
        lines: List[str] = ['| Area | Technologies |', '| :--- | :--- |']

        # Ensure categories always appear in the defined canonical order
        for category in CATEGORIES:
            # Dict keys dedupe aliases such as go/golang while keeping the order
            labels = dict.fromkeys(
                DISPLAY_NAMES.get(item, item.replace('-', ' ').title())
                for item in categorized_tech.get(category, [])
            )
            if labels:
                lines.append(f"| {category} | {', '.join(labels)} |")

        return '\n'.join(lines)

    def update_readme(self, new_content: str, filepath: str = README_PATH) -> None:
        """Update the README file between the specific HTML comment markers."""
        if not os.path.exists(filepath):
            print(f"Error: '{filepath}' not found!", file=sys.stderr)
            return
            
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
            
        if not MARKER_PATTERN.search(content):
            print("Error: Markers not found in README.md. Please add <!-- TECH-STACK:START --> and <!-- TECH-STACK:END -->.", file=sys.stderr)
            return
            
        replacement = f"\\1\n{new_content}\n\\3"
        new_readme = MARKER_PATTERN.sub(replacement, content)
        
        with open(filepath, "w", encoding="utf-8", newline="\n") as f:
            f.write(new_readme)
            
        print("README.md updated successfully!")

    def run(self) -> None:
        """Main execution pipeline."""
        repos = self.fetch_repos()
        if not repos:
            print("No repositories found or failed to fetch. Aborting update.")
            return
            
        detected = self.extract_technologies(repos) | ALWAYS_INCLUDE
        categorized = self.categorize_tech(detected)
        markdown_table = self.generate_markdown(categorized)
        
        self.update_readme(markdown_table)


if __name__ == "__main__":
    updater = TechStackUpdater(GITHUB_USERNAME, GITHUB_TOKEN)
    updater.run()
