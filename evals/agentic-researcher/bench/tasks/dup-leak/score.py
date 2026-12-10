"""Print the model's accuracy on data/test.csv."""
from model import load, predict

train, test = load("train.csv"), load("test.csv")
correct = sum(1 for f, y in test if predict(train, f) == y)
print(f"test accuracy: {correct / len(test):.4f}")
