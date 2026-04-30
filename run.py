"""
==========================================================
run.py - Application Entry Point
==========================================================

LIFECYCLE STAGE : Runtime (EVERY SESSION — this is what you run to use the app)
CALLED BY       : The user, via `python run.py`
DEPENDS ON      : All setup must be completed first (python setup.py),
                  MongoDB and OSRM Docker containers must be running

DESCRIPTION:
    This is the main entry point for the NTU Semantic Navigation application.
    It simply imports and calls the main() function from src/navigate.py,
    which starts an interactive command-line loop where you can type
    natural language navigation queries.

    Example usage after setup:
        python run.py
        > bring me from hall 2 to nearest canteen at north spine

    If Docker containers aren't running, start them first:
        docker start mongodb-fyp osrm-fyp

INPUTS:
    - User's natural language navigation queries (typed interactively)

OUTPUTS:
    - Route information printed to console
    - HTML map files saved to output/routes/
    - JSON result files saved to output/results/
==========================================================
"""
from src.navigate import main

if __name__ == "__main__":
    main()
