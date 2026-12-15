def published_reference():
    return {
        "publisher": "World Steel Association",
        "publication": "Sustainability Indicators Report 2026",
        "publication_date": "2026-12-09",
        "reporting_year": 2025,
        "source_url": (
            "https://worldsteel.org/wp-content/uploads/"
            "Sustainability-Indicators-2026.pdf"
        ),
        "source_page": 5,
        "industry": "Steel manufacturing",
        "unit": "tCO2e per tonne of crude steel",
        "boundary": "GHG emissions including upstream mining",
        "reference_type": "published industry aggregates",
        "simulated": False,
        "values": {
            "global_average": 2.17,
            "blast_furnace_basic_oxygen": 2.65,
            "scrap_electric_arc": 0.76,
            "direct_reduced_iron_electric_arc": 1.67,
        },
        "comparison_status": "not_comparable",
        "comparison_reasons": [
            "Company-specific steel production is not established",
            "Annual reference versus monthly company records",
            "Different emissions boundaries",
        ],
        "performance_ranking": None,
        "human_review_required": True,
    }
