"""
Intermediate Python lesson: analyzing data with NumPy

Practice:
    - dataclasses and type hints
    - list comprehensions
    - functions with input validation
    - vectorized NumPy calculations
    - 2D array indexing and boolean masks
    - summaries and correlation

Run with: python "Data Camp Training.py"
"""
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Person:
    """Store one person's measurements together as a single record."""

    name: str
    height_m: float
    weight_kg: float


def calculate_bmi(weights: np.ndarray, heights: np.ndarray) -> np.ndarray:
    """Calculate BMI for matching one-dimensional weight and height arrays."""
    if weights.ndim != 1 or heights.ndim != 1:
        raise ValueError("Weights and heights must be one-dimensional arrays.")
    if weights.shape != heights.shape:
        raise ValueError("There must be one height for every weight.")
    if not np.isfinite(weights).all() or not np.isfinite(heights).all():
        raise ValueError("Measurements must contain finite numbers.")
    if np.any(weights <= 0) or np.any(heights <= 0):
        raise ValueError("Heights and weights must be greater than zero.")

    # NumPy applies this formula to every person without a Python loop.
    return weights / np.square(heights)


def main() -> None:
    """Build the example dataset and walk through common analysis steps."""
    people = (
        Person("Person 1", 1.73, 65.4),
        Person("Person 2", 1.68, 59.2),
        Person("Person 3", 1.71, 68.5),
        Person("Person 4", 1.89, 78.9),
        Person("Person 5", 1.79, 74.3),
    )

    # A list comprehension extracts each measurement from the records.
    heights = np.array([person.height_m for person in people], dtype=float)
    weights = np.array([person.weight_kg for person in people], dtype=float)
    bmi = calculate_bmi(weights, heights)

    # Rows are measurements; columns are people. The shape is (3, 5).
    measurements = np.vstack((heights, weights, bmi))
    measurement_names = ("Height (m)", "Weight (kg)", "BMI")

    print("1. Measurement matrix (rows are measurements, columns are people)")
    print(np.round(measurements, 2))
    print(f"   Shape: {measurements.shape}")

    # Select one column to get every measurement for the first person.
    first_person = measurements[:, 0]
    print("\n2. First person's measurements")
    for label, value in zip(measurement_names, first_person):
        print(f"   {label}: {value:.2f}")

    # Summarize BMI on its own rather than averaging values with different units.
    average_bmi = float(np.mean(bmi))
    print(f"\n3. Average BMI: {average_bmi:.2f}")

    # A boolean mask selects people whose BMI is above the dataset average.
    above_average = bmi > average_bmi
    above_average_people = [
        person for person, is_above in zip(people, above_average) if is_above
    ]
    print("   People above the average BMI:")
    for person, person_bmi in zip(above_average_people, bmi[above_average]):
        print(f"   - {person.name}: {person_bmi:.2f}")

    # np.corrcoef treats each row as a variable and compares it with the others.
    correlation = np.corrcoef(measurements)
    print("\n4. Correlation between height, weight, and BMI")
    print(np.round(correlation, 2))
    print("   Correlation describes association; it does not prove causation.")


if __name__ == "__main__":
    main()
