import argparse
import base64
import json
import re
import sys
import time
from typing import Dict, List, Set, Optional

import requests
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Prompt

# Try to import toml parser
try:
    import tomllib
except ImportError:
    try:
        import tomli as tomllib
    except ImportError:
        tomllib = None

# Initialize Rich Console
console = Console()

# --- Configuration ---
GITHUB_API_URL = "https://api.github.com"
FILES_OF_TRUTH = {
    "requirements.txt": "Python",
    "pyproject.toml": "Python",
    "Pipfile": "Python",
    "package.json": "JavaScript/Node",
    "pom.xml": "Java",
    "Dockerfile": "Docker",
    "go.mod": "Go"
}

# Simple categorization dictionary
SKILL_CATEGORIES = {
    # Data Science & AI
    "pandas": "Data Science", "numpy": "Data Science", "scipy": "Data Science",
    "scikit-learn": "Machine Learning", "sklearn": "Machine Learning",
    "tensorflow": "Deep Learning", "keras": "Deep Learning", "pytorch": "Deep Learning",
    "torch": "Deep Learning", "matplotlib": "Data Viz", "seaborn": "Data Viz",
    "plotly": "Data Viz", "streamlit": "Data App", "jupyter": "Data Science",
    "opencv": "Computer Vision", "cv2": "Computer Vision",
    
    # Web Frameworks (Python)
    "django": "Backend (Python)", "flask": "Backend (Python)", "fastapi": "Backend (Python)",
    "starlette": "Backend (Python)", "tornado": "Backend (Python)",
    
    # Web Frameworks (JS)
    "react": "Frontend", "vue": "Frontend", "angular": "Frontend",
    "next": "Fullstack (JS)", "nuxt": "Fullstack (JS)", "svelte": "Frontend",
    "express": "Backend (Node)", "nest": "Backend (Node)",
    
    # Utilities
    "requests": "HTTP Client", "httpx": "HTTP Client", "aiohttp": "Async HTTP",
    "beautifulsoup4": "Scraping", "scrapy": "Scraping", "selenium": "Automation",
    "playwright": "Automation", "sqlalchemy": "ORM", "pydantic": "Validation",
    "pytest": "Testing", "unittest": "Testing",
    
    # Infrastructure
    "docker": "Containerization", "kubernetes": "Orchestration",
    "aws-sdk": "Cloud (AWS)", "boto3": "Cloud (AWS)",
    "firebase": "BaaS",
}

class GitHubAuditor:
    def __init__(self, username: str, token: Optional[str] = None):
        self.username = username
        self.headers = {"Accept": "application/vnd.github.v3+json"}
        if token:
            self.headers["Authorization"] = f"token {token}"
        self.skills_found: Dict[str, Set[str]] = {}  # {Category: {Skill, ...}}
        self.repos_scanned = 0
        self.files_found = 0

    def get_user_repos(self) -> List[Dict]:
        """Fetches public repositories for the user."""
        repos = []
        page = 1
        per_page = 30 # Limit per page
        # Limit to first 30-60 repos to avoid long wait times in this demo
        max_pages = 2 
        
        with console.status(f"[bold green]Fetching repositories for {self.username}...") as status:
            while page <= max_pages:
                url = f"{GITHUB_API_URL}/users/{self.username}/repos?type=public&per_page={per_page}&page={page}"
                try:
                    status.update(f"Fetching page {page}...")
                    response = requests.get(url, headers=self.headers)
                    if response.status_code == 404:
                        console.print(f"[bold red]User '{self.username}' not found.[/bold red]")
                        sys.exit(1)
                    elif response.status_code == 403:
                        console.print("[bold red]API Rate limit exceeded.[/bold red] Try using a Personal Access Token.")
                        sys.exit(1)
                    elif response.status_code != 200:
                        console.print(f"[red]Error fetching repos: {response.status_code}[/red]")
                        break
                    
                    data = response.json()
                    if not data:
                        break
                    
                    repos.extend(data)
                    page += 1
                    # Basic rate limit check
                    if int(response.headers.get('X-RateLimit-Remaining', 10)) < 2:
                        console.print("[yellow]Approaching rate limit, stopping fetch.[/yellow]")
                        break
                except requests.RequestException as e:
                    console.print(f"[red]Network error: {e}[/red]")
                    sys.exit(1)
        
        return repos

    def get_raw_file_content(self, repo_full_name: str, branch: str, filepath: str) -> Optional[str]:
        """Fetches raw content of a file from GitHub."""
        # Using raw.githubusercontent.com is faster than API for content
        url = f"https://raw.githubusercontent.com/{repo_full_name}/{branch}/{filepath}"
        try:
            response = requests.get(url)
            if response.status_code == 200:
                return response.text
            return None
        except requests.RequestException:
            return None

    def parse_requirements_txt(self, content: str):
        """Extracts libraries from requirements.txt."""
        for line in content.splitlines():
            line = line.strip()
            # Ignore comments and flags
            if not line or line.startswith('#') or line.startswith('-'):
                continue
            # Simple regex to get package name mainly
            # Handles: package==1.0, package>=1.0, package
            match = re.match(r'^([a-zA-Z0-9_\-]+)', line)
            if match:
                self.record_skill(match.group(1))

    def parse_package_json(self, content: str):
        """Extracts dependencies from package.json."""
        try:
            data = json.loads(content)
            deps = data.get("dependencies", {})
            dev_deps = data.get("devDependencies", {})
            for dep in deps:
                self.record_skill(dep)
            for dep in dev_deps:
                self.record_skill(dep)
        except json.JSONDecodeError:
            pass

    def parse_pyproject_toml(self, content: str):
        """Extracts dependencies from pyproject.toml."""
        if not tomllib:
            # Fallback basic parsing if no toml parser available
            in_dependencies = False
            for line in content.splitlines():
                if "[tool.poetry.dependencies]" in line or "[project.dependencies]" in line:
                    in_dependencies = True
                    continue
                if line.startswith("[") and in_dependencies:
                    in_dependencies = False
                
                if in_dependencies:
                    match = re.match(r'^([a-zA-Z0-9_\-]+)\s*=', line.strip())
                    if match:
                        self.record_skill(match.group(1))
            return

        try:
            data = tomllib.loads(content)
            # Try poetry format
            poetry_deps = data.get("tool", {}).get("poetry", {}).get("dependencies", {})
            for dep in poetry_deps:
                if dep != "python":
                    self.record_skill(dep)
            # Try standard project.dependencies
            project_deps = data.get("project", {}).get("dependencies", [])
            for dep in project_deps:
                 match = re.match(r'^([a-zA-Z0-9_\-]+)', dep)
                 if match:
                     self.record_skill(match.group(1))
        except Exception:
            pass

    def parse_pom_xml(self, content: str):
        """Simple parse for artifactId in pom.xml."""
        # Regex is safer than XML parser for simple extraction without namespaces sometimes
        matches = re.findall(r'<artifactId>(.*?)</artifactId>', content)
        for match in matches:
            self.record_skill(match)

    def parse_go_mod(self, content: str):
        """Extracts modules from go.mod."""
        for line in content.splitlines():
            line = line.strip()
            if "github.com" in line or "golang.org" in line:
                parts = line.split()
                if len(parts) > 0:
                    self.record_skill(parts[0])

    def record_skill(self, raw_name: str):
        """Categorizes and records the skill."""
        name = raw_name.lower()
        if name in ["python", "node", "java"]: return # Skip languages themselves if listed as deps
        
        category = SKILL_CATEGORIES.get(name, "Uncategorized / Libraries")
        
        if category not in self.skills_found:
            self.skills_found[category] = set()
        self.skills_found[category].add(raw_name)

    def audit(self):
        """Main execution flow."""
        repos = self.get_user_repos()
        if not repos:
            console.print("[yellow]No public repositories found or fetched.[/yellow]")
            return

        console.print(f"[bold blue]Found {len(repos)} repositories. Scanning for skills...[/bold blue]")
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            transient=True
        ) as progress:
            task = progress.add_task("Scanning repos...", total=len(repos))
            
            for repo in repos:
                repo_name = repo["name"]
                full_name = repo["full_name"]
                default_branch = repo.get("default_branch", "main")
                progress.update(task, description=f"Scanning {repo_name}...")
                
                # Check each file of truth
                filtered_files = FILES_OF_TRUTH.copy()
                
                # Optimization logic based on language (optional, but good)
                repo_lang = repo.get("language")
                
                for filename, tech in filtered_files.items():
                    content = self.get_raw_file_content(full_name, default_branch, filename)
                    if content:
                        self.files_found += 1
                        # Special handling for Dockerfile (flags "Docker" skill directly)
                        if filename == "Dockerfile":
                            self.record_skill("docker")
                            continue
                            
                        # Parse content based on file type
                        if filename == "requirements.txt":
                            self.parse_requirements_txt(content)
                        elif filename == "package.json":
                            self.parse_package_json(content)
                        elif filename == "pyproject.toml":
                            self.parse_pyproject_toml(content)
                        elif filename == "pom.xml":
                            self.parse_pom_xml(content)
                        elif filename == "go.mod":
                            self.parse_go_mod(content)
                            
                self.repos_scanned += 1
                progress.advance(task)

    def export_to_markdown(self):
        """Exports the full report to a Markdown file."""
        filename = f"reporte_{self.username}.md"
        with open(filename, "w", encoding="utf-8") as f:
            f.write(f"# GitHub Skill Auditor Report: {self.username}\n\n")
            f.write(f"**Stats:** {self.repos_scanned} Repositories Scanned | {self.files_found} Dependency Files Found\n\n")
            f.write("## Detected Technology Stack\n\n")
            
            if not self.skills_found:
                f.write("> No significant dependencies found.\n")
                return

            f.write("| Category | Libraries / Tools Used |\n")
            f.write("| --- | --- |\n")
            
            sorted_cats = sorted(self.skills_found.keys())
            if "Uncategorized / Libraries" in sorted_cats:
                sorted_cats.remove("Uncategorized / Libraries")
                sorted_cats.append("Uncategorized / Libraries")

            for category in sorted_cats:
                skills = ", ".join(sorted(self.skills_found[category]))
                # No truncation for the file output
                f.write(f"| {category} | {skills} |\n")
        
        console.print(f"\n[bold green]Reporte completo exportado a: {filename}[/bold green]")

    def display_report(self):
        """Generates the final Rich report."""
        console.print(Panel(f"[bold gold1]GitHub Skill Auditor Report: {self.username}[/bold gold1]"))
        
        console.print(f"Stats: [bold]{self.repos_scanned}[/bold] Repositories Scanned | [bold]{self.files_found}[/bold] Dependency Files Found")
        console.print("-" * 50)
        
        if not self.skills_found:
            console.print("[italic red]No significant dependencies found in scanned files.[/italic red]")
            return

        # Create tables for top categories
        # Sort categories by importance (defined crudely by simple list order + alpha)
        
        table = Table(title="Detected Technology Stack", show_header=True, header_style="bold magenta")
        table.add_column("Category", style="cyan", no_wrap=True)
        table.add_column("Libraries / Tools Used", style="green")

        # Group "Uncategorized" last
        sorted_cats = sorted(self.skills_found.keys())
        if "Uncategorized / Libraries" in sorted_cats:
            sorted_cats.remove("Uncategorized / Libraries")
            sorted_cats.append("Uncategorized / Libraries")

        for category in sorted_cats:
            skills = ", ".join(sorted(self.skills_found[category]))
            # Truncate long lists
            if len(skills) > 100:
                skills = skills[:97] + "..."
            table.add_row(category, skills)

        console.print(table)


def main():
    console.print("[bold green]GitHub Skill Auditor CLI[/bold green]")
    username = Prompt.ask("Enter GitHub Username to Audit")
    token = Prompt.ask("Enter GitHub Personal Access Token (Optional, press Enter to skip)", password=True)
    
    if token.strip() == "":
        token = None
    
    auditor = GitHubAuditor(username, token)
    auditor.audit()
    auditor.display_report()
    auditor.export_to_markdown()

if __name__ == "__main__":
    main()
