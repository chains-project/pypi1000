# The pypi1000 Dataset

A dataset of 1000 popular PyPI packages mapped to their corresponding GitHub repositories.

## Goal

The goal of this dataset is to provide a reliable mapping between PyPI packages and their source code repositories on GitHub. This can be used for research on:
- **PyPI Ecosystem:** Analyzing trends and dependencies.
- **Reproducible Builds:** Verifying that PyPI packages match their source code.
- **Provenance:** Tracking the origin and history of packages to ensure security and integrity.

## Dataset Structure

The main data is stored in `repos.json`. It is a JSON object where:
- **Keys:** The PyPI package name.
- **Values:** The canonical GitHub repository URL.

Example:
```json
{
    "idna": "https://github.com/kjd/idna",
    "certifi": "https://github.com/certifi/python-certifi",
    "urllib3": "https://github.com/urllib3/urllib3"
}
```

## How the Dataset was Built

The dataset was generated using the `crawl_pypi.py` script, which follows these steps:

1.  **Identify Top Packages:** Fetches a list of top PyPI packages from [top-pypi-packages](https://hugovk.github.io/top-pypi-packages/top-pypi-packages-30-days.json) and PyPI's RSS feed.
2.  **Extract Metadata:** For each package, it queries the PyPI JSON API to find GitHub URLs in the `home_page` or `project_urls` fields.
3.  **Validation:** Each repository is checked via the GitHub API to ensure it exists and is publicly accessible.

## License

This dataset and the associated scripts are licensed under the [MIT License](LICENSE).
