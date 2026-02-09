import requests
import concurrent.futures
import time
import sys
import os
import json

def get_top_packages(limit=10000):
    """Fetches the top PyPI packages from a reliable source."""
    url = "https://hugovk.github.io/top-pypi-packages/top-pypi-packages-30-days.json"
    print(f"Fetching top packages from {url}...")
    packages = []
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        packages = [row["project"] for row in data["rows"]]
        print(f"Found {len(packages)} top packages.")
    except Exception as e:
        print(f"Error fetching top packages: {e}")

    # Strategy 2: If we don't have enough, try to get recent updates from RSS
    if len(packages) < limit:
        print("Fetching recently updated packages from RSS...")
        try:
            rss_url = "https://pypi.org/rss/updates.xml"
            response = requests.get(rss_url, timeout=10)
            if response.status_code == 200:
                import re
                # Simple regex to extract package names from RSS
                recent = re.findall(r"<title>([^< ]+) ", response.text)
                for p in recent:
                    if p not in packages:
                        packages.append(p)
                print(f"Added {len(recent)} recent packages from RSS.")
        except Exception as e:
            print(f"Error fetching RSS: {e}")

    # Strategy 3: Just guess some names or use a broader list if needed.
    # For now, let's just return what we have and increase the limit.
    return packages[:limit]

def get_repo_url(package_name):
    """
    Fetches the PyPI metadata for a package and extracts a GitHub repository URL.
    Returns the first valid-looking GitHub URL found, or None.
    """
    url = f"https://pypi.org/pypi/{package_name}/json"
    try:
        response = requests.get(url, timeout=5)
        if response.status_code != 200:
            return None
        data = response.json()
        info = data.get("info", {})
        
        candidates = []
        
        # Check home_page
        home_page = info.get("home_page")
        if home_page and "github.com" in home_page:
            candidates.append(home_page)
            
        # Check project_urls
        project_urls = info.get("project_urls") or {}
        if project_urls:
            for key, value in project_urls.items():
                if value and "github.com" in value:
                    candidates.append(value)
        
        # Clean and filter candidates
        valid_candidates = []
        for url in candidates:
            # Basic cleanup
            if url.endswith(".git"):
                url = url[:-4]
            if url.endswith("/"):
                url = url[:-1]
            
            # Ensure it looks like a repo (github.com/user/repo)
            parts = url.split("github.com/")[-1].split("/")
            if len(parts) >= 2:
                # Reconstruct canonical URL to avoid issues /issues, /pulls etc
                canonical = f"https://github.com/{parts[0]}/{parts[1]}"
                if canonical not in valid_candidates:
                    valid_candidates.append(canonical)
                    
        return valid_candidates
    except Exception:
        return []

def check_url(url):
    """Checks if a GitHub repository exists using the GitHub API with rate limit handling."""
    try:
        parts = url.split("github.com/")
        if len(parts) < 2:
            return False
        
        path_parts = parts[1].strip("/").split("/")
        if len(path_parts) < 2:
            return False
            
        owner, repo = path_parts[0], path_parts[1]
        api_url = f"https://api.github.com/repos/{owner}/{repo}"
        
        headers = {
            "Accept": "application/vnd.github.v3+json"
        }
        
        token = os.environ.get("GITHUB_TOKEN")
        if token:
            headers["Authorization"] = f"token {token}"
            
        while True:
            response = requests.get(api_url, headers=headers, timeout=5)
            
            if response.status_code == 403:
                # Check for rate limiting
                reset_time = response.headers.get("X-RateLimit-Reset")
                remaining = response.headers.get("X-RateLimit-Remaining")
                
                if remaining == "0" and reset_time:
                    wait_time = max(int(reset_time) - int(time.time()), 0) + 1
                    print(f"Rate limit hit. Sleeping for {wait_time} seconds...")
                    time.sleep(wait_time)
                    continue
                elif "rate limit" in response.text.lower():
                    # Fallback sleep if headers are missing but body indicates rate limit
                    print("Rate limit likely hit. Sleeping for 60 seconds...")
                    time.sleep(60)
                    continue

            return response.status_code == 200
    except Exception as e:
        return False

def process_package(package_name):
    """
    Orchestrates the check for a single package.
    Returns a valid GitHub URL if found, else None.
    """
    repo_urls = get_repo_url(package_name)
    for url in repo_urls:
        if check_url(url):
            return url
    return None

def main():
    target_count = 1000
    found_repos = {} # Map package_name -> repo_url
    seen_repos = set() # To ensure unique repos
    packages = get_top_packages(limit=10000) # Fetch much more than needed
    
    if not packages:
        print("No packages found to crawl.")
        return

    print(f"Starting crawl to find {target_count} valid GitHub repositories...")
    
    # Use a ThreadPoolExecutor for concurrency
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        future_to_package = {executor.submit(process_package, pkg): pkg for pkg in packages}
        
        for future in concurrent.futures.as_completed(future_to_package):
            pkg = future_to_package[future]
            try:
                result = future.result()
                if result:
                    if result not in seen_repos:
                        seen_repos.add(result)
                        found_repos[pkg] = result
                        print(f"[{len(found_repos)}/{target_count}] Found: {result} (from {pkg})")
                        
                        # Append to txt file immediately
                        with open("valid_github_repos.txt", "a") as f:
                            f.write(result + "\n")
                        
                        # Update repos.json periodically or at least once at the end
                        # For safety, let's write it every 10 found
                        if len(found_repos) % 10 == 0:
                            with open("repos.json", "w") as f:
                                json.dump(found_repos, f, indent=4)
                            
                    if len(found_repos) >= target_count:
                        print("Target reached!")
                        executor.shutdown(wait=False, cancel_futures=True)
                        break
            except Exception as e:
                pass

    # Final write for repos.json
    with open("repos.json", "w") as f:
        json.dump(found_repos, f, indent=4)

    print(f"Finished. Found {len(found_repos)} repositories.")
    print("List saved to 'valid_github_repos.txt' and 'repos.json'")

if __name__ == "__main__":
    # clear the file if it exists
    with open("valid_github_repos.txt", "w") as f:
        pass
    main()