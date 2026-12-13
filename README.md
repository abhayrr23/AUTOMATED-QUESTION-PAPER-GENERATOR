# AUTOMATED-QUESTION-PAPER-GENERATOR
Generates balanced, ready-to-print question papers from a question bank in one command. Each paper covers the whole syllabus, follows a difficulty mix, and multiple sets (A, B, C) share as few questions as possible.

Problem

Setting a fair question paper by hand is slow, and it is hard to make sure every unit is covered, difficulty is balanced, and different sets do not repeat questions.

Features
Question bank in a simple CSV: unit, marks, difficulty (easy/medium/hard), Bloom level
Paper structure (sections, number of questions, marks) set in config.json
Syllabus coverage: units that are under-represented get priority in every pick
Difficulty balance: follows a target mix, e.g. 30% easy, 50% medium, 20% hard
Multiple sets with minimal overlap between them
Reproducible: the same --seed gives the same papers
Output as .txt and .docx, plus a blueprint_report.csv for analysis
Clear errors, e.g. when the bank has too few questions for a section
How It Works

For every question slot the generator scores each candidate:

score = random
      + 2 / (1 + questions already picked from its unit)    # coverage
      + 1.5 if its difficulty is still below target          # balance
      + 3   if not used in an earlier set                    # uniqueness

and picks the highest score. Randomness keeps papers different; the bonuses keep them fair.

Project Structure
question_paper_generator.py   core logic (loading, scoring, formatting)
main.py                       command line interface
question_bank.csv             sample bank: 36 DBMS questions in 4 units
config.json                   paper layout and difficulty mix
test_generator.py             6 unit tests
sample_output/                example papers for 3 sets
How to Run
bash
pip install -r requirements.txt
python main.py                                  # 3 sets with a random seed
python main.py --sets 2 --seed 42 --out papers  # reproducible
python main.py --bank my_bank.csv --config my_config.json
python -m unittest                              # run tests

Question bank format (question_bank.csv):

id,unit,question,marks,difficulty,bloom
Q001,1,Define a DBMS.,2,easy,Remember
Sample Result (seed 42, 50-mark paper, 3 sets)
Set	Questions	Marks	Questions per unit (1/2/3/4)	Easy / Medium / Hard
A	11	50	2 / 3 / 3 / 3	4 / 6 / 1
B	11	50	3 / 3 / 3 / 2	3 / 6 / 2
C	11	50	3 / 3 / 2 / 3	5 / 5 / 1

No question is repeated across the three sets. See sample_output/ for the full papers.

Testing

Tests check that total marks match, no duplicates appear in a paper, every unit is covered (across 30 different seeds), the same seed reproduces the same paper, sets do not overlap, and a too-small bank produces a clear error.

Limitations
The sample bank is small (36 questions). Real use needs a larger bank per subject.
Question text is not checked for semantic similarity, so two differently worded questions on the same concept can appear together.
Difficulty and Bloom labels come from the person who writes the bank.
Multiple-choice questions and diagrams are not supported yet.
Future Work
MCQ support with options and answer key
Semantic similarity check to avoid near-duplicate questions
Web interface (Streamlit) for teachers to upload a bank and download papers
Track past exams to avoid repeating questions across years
