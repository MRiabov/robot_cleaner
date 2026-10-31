"""Contracts for shared final-scene asset command arguments."""

from argparse import ArgumentParser

from robot_cleaner.simulation.infrastructure.openusd.ordinary_asset_catalog import (
    O8CatalogProfile,
)
from scripts.qualification.final_scene_assets import add_m8_final_asset_arguments


def test_final_scene_assets_default_to_quick_review_catalog() -> None:
    parser = ArgumentParser()
    add_m8_final_asset_arguments(parser)

    options = parser.parse_args([])

    assert options.o8_profile is O8CatalogProfile.QUICK_PIPELINE_REVIEW


def test_final_scene_assets_allow_qualification_catalog_default() -> None:
    parser = ArgumentParser()
    add_m8_final_asset_arguments(parser, default_o8_profile=O8CatalogProfile.M8_REVIEW)

    options = parser.parse_args([])

    assert options.o8_profile is O8CatalogProfile.M8_REVIEW
