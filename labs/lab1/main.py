import os
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))
from labs.lab1 import task1, task2, task3


def main():
    print(" ДЕМОНСТРАЦІЯ ЛАБОРАТОРНОЇ РОБОТИ №1 \n")

    task1.main()

    task2.main()

    task3.main()


if __name__ == "__main__":
    main()
