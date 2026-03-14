import re
from rapidfuzz import fuzz, process


# Comprehensive skill taxonomy grouped by category
SKILL_TAXONOMY = {
    "Programming Language": [
        "Python", "Java", "JavaScript", "TypeScript", "C", "C++", "C#", "Go", "Golang",
        "Rust", "Ruby", "PHP", "Swift", "Kotlin", "Scala", "R", "MATLAB", "Perl",
        "Dart", "Lua", "Haskell", "Elixir", "Clojure", "Groovy", "Shell", "Bash",
        "PowerShell", "VBA", "Assembly", "Objective-C", "COBOL", "Fortran",
    ],
    "Web Framework": [
        "React", "React.js", "Angular", "Vue.js", "Vue", "Next.js", "Nuxt.js",
        "Svelte", "Django", "Flask", "FastAPI", "Spring", "Spring Boot",
        "Express", "Express.js", "Node.js", "ASP.NET", ".NET", "Laravel",
        "Ruby on Rails", "Rails", "Symfony", "Gin", "Fiber", "Nest.js", "NestJS",
        "Gatsby", "Remix", "Blazor",
    ],
    "Mobile": [
        "Flutter", "React Native", "Android", "iOS", "SwiftUI", "Xamarin",
        "Ionic", "Cordova", "Jetpack Compose",
    ],
    "Database": [
        "SQL", "MySQL", "PostgreSQL", "MongoDB", "Redis", "Cassandra",
        "DynamoDB", "Oracle", "SQL Server", "SQLite", "MariaDB",
        "Elasticsearch", "Neo4j", "CouchDB", "Firebase", "Firestore",
        "Supabase", "CosmosDB", "InfluxDB", "TimescaleDB",
    ],
    "Cloud & DevOps": [
        "AWS", "Amazon Web Services", "Azure", "GCP", "Google Cloud",
        "Docker", "Kubernetes", "Terraform", "Ansible", "Jenkins",
        "CI/CD", "GitHub Actions", "GitLab CI", "CircleCI", "Travis CI",
        "Helm", "Prometheus", "Grafana", "Nginx", "Apache",
        "Heroku", "Vercel", "Netlify", "DigitalOcean", "CloudFormation",
        "Pulumi", "Vagrant", "OpenShift",
    ],
    "Data & ML": [
        "Machine Learning", "Deep Learning", "NLP", "Natural Language Processing",
        "Computer Vision", "TensorFlow", "PyTorch", "Keras", "Scikit-learn",
        "Pandas", "NumPy", "SciPy", "Matplotlib", "Seaborn", "Plotly",
        "Spark", "PySpark", "Hadoop", "Hive", "Kafka", "Airflow",
        "dbt", "Snowflake", "Databricks", "BigQuery", "Redshift",
        "Tableau", "Power BI", "Looker", "Metabase",
        "BERT", "GPT", "LLM", "RAG", "LangChain", "Hugging Face",
        "OpenCV", "YOLO", "Stable Diffusion", "XGBoost", "LightGBM",
        "Random Forest", "Neural Network", "CNN", "RNN", "LSTM", "GAN",
        "Reinforcement Learning", "Feature Engineering", "MLOps",
    ],
    "Tools & Platforms": [
        "Git", "GitHub", "GitLab", "Bitbucket", "SVN", "Mercurial",
        "Jira", "Confluence", "Trello", "Asana", "Notion",
        "Figma", "Sketch", "Adobe XD", "Photoshop", "Illustrator",
        "VS Code", "IntelliJ", "Eclipse", "Vim", "Emacs",
        "Postman", "Swagger", "REST", "RESTful", "GraphQL", "gRPC",
        "Webpack", "Babel", "Vite", "ESLint", "Prettier",
        "npm", "yarn", "pip", "Maven", "Gradle",
        "Linux", "Ubuntu", "CentOS", "Windows Server",
    ],
    "Testing": [
        "Unit Testing", "Integration Testing", "E2E Testing",
        "Jest", "pytest", "JUnit", "Selenium", "Cypress", "Playwright",
        "Mocha", "Chai", "TestNG", "Mockito", "RSpec",
        "TDD", "BDD", "Load Testing", "Performance Testing",
    ],
    "Security": [
        "Cybersecurity", "Penetration Testing", "OWASP", "OAuth", "JWT",
        "SSL", "TLS", "Encryption", "Firewall", "SIEM",
        "SOC", "Vulnerability Assessment", "IDS", "IPS",
    ],
    "Methodology": [
        "Agile", "Scrum", "Kanban", "Waterfall", "DevOps",
        "Microservices", "Serverless", "SOA", "Event-Driven",
        "Domain-Driven Design", "DDD", "SOLID", "Design Patterns",
        "OOP", "Functional Programming",
    ],
    "Soft Skills": [
        "Leadership", "Communication", "Problem Solving", "Teamwork",
        "Time Management", "Critical Thinking", "Adaptability",
        "Project Management", "Presentation", "Mentoring",
        "Stakeholder Management", "Conflict Resolution",
        "Decision Making", "Strategic Planning",
    ],
    "Other Technical": [
        "HTML", "HTML5", "CSS", "CSS3", "SASS", "LESS", "Tailwind",
        "Bootstrap", "jQuery", "AJAX", "JSON", "XML", "YAML",
        "WebSocket", "PWA", "SPA", "SSR", "API", "SDK",
        "Blockchain", "Solidity", "Web3", "Smart Contracts",
        "IoT", "Embedded Systems", "RTOS", "Arduino", "Raspberry Pi",
        "CAD", "CATIA", "SolidWorks", "AutoCAD",
        "SAP", "Salesforce", "ServiceNow", "Workday",
        "WordPress", "Drupal", "Magento", "Shopify",
        "Unity", "Unreal Engine", "Blender", "Three.js",
    ],
}

# Flatten taxonomy for lookup
_SKILL_FLAT = {}
for category, skills in SKILL_TAXONOMY.items():
    for skill in skills:
        _SKILL_FLAT[skill.lower()] = {"name": skill, "category": category}


class SkillExtractor:
    """Extract skills from resume text using taxonomy-based matching."""

    def __init__(self, fuzzy_threshold: int = 85):
        self.fuzzy_threshold = fuzzy_threshold
        # Build word-boundary regex patterns for exact matching
        self._patterns = {}
        for skill_lower, info in _SKILL_FLAT.items():
            # Escape special regex characters in skill names
            escaped = re.escape(info["name"])
            self._patterns[skill_lower] = re.compile(
                rf"\b{escaped}\b", re.IGNORECASE
            )

    def extract_skills(self, text: str) -> list:
        """Extract skills from text.

        Returns list of dicts: [{"skill": str, "category": str, "confidence": float}]
        """
        found = {}

        # Phase 1: Exact word-boundary matching
        for skill_lower, pattern in self._patterns.items():
            if pattern.search(text):
                info = _SKILL_FLAT[skill_lower]
                found[skill_lower] = {
                    "skill": info["name"],
                    "category": info["category"],
                    "confidence": 1.0,
                }

        # Phase 2: Fuzzy matching — use rapidfuzz.process for speed
        # Build unique n-grams (deduplicate to reduce work)
        words = text.split()[:500]  # limit to first 500 words
        ngram_set = set()
        for n in (1, 2, 3):
            for i in range(len(words) - n + 1):
                ngram = " ".join(words[i : i + n])
                ngram_clean = re.sub(r"[^a-zA-Z0-9\s.+#\-]", "", ngram).strip().lower()
                if ngram_clean and len(ngram_clean) >= 2:
                    ngram_set.add(ngram_clean)

        # Only check skills not already found via exact match
        remaining_skills = {k: v for k, v in _SKILL_FLAT.items() if k not in found}
        if remaining_skills and ngram_set:
            skill_names = list(remaining_skills.keys())
            for ngram in ngram_set:
                results = process.extract(
                    ngram, skill_names,
                    scorer=fuzz.ratio,
                    score_cutoff=self.fuzzy_threshold, limit=3
                )
                for match_name, score, _ in results:
                    if match_name not in found:
                        info = _SKILL_FLAT[match_name]
                        found[match_name] = {
                            "skill": info["name"],
                            "category": info["category"],
                            "confidence": round(score / 100.0, 2),
                        }

        return list(found.values())

    def extract_skill_names(self, text: str) -> list:
        """Extract just the skill names (convenience method)."""
        return [s["skill"] for s in self.extract_skills(text)]
