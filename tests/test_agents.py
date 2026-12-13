import unittest
from unittest.mock import patch
from core.router import detect_intent
from agents.viva_agent import generate_questions, evaluate_answer

class RouterTests(unittest.TestCase):
    def test_routes(self):
        self.assertEqual(detect_intent("Summarize this paper"),"summarise")
        self.assertEqual(detect_intent("Explain the main algorithm"),"concepts")
        self.assertEqual(detect_intent("Make a presentation"),"presentation")
        self.assertEqual(detect_intent("Give me viva practice questions"),"viva_questions")
        self.assertEqual(detect_intent("Evaluate my answer"),"viva_evaluation")
        with patch("core.router.invoke_lcel", return_value="question_answer"):
            self.assertEqual(detect_intent("What did the experiment find?"),"question_answer")


class ExistingVivaAgentTests(unittest.TestCase):
    def test_generate_questions_remains_paper_grounded(self):
        response = '{"questions":[{"question":"What is the objective?","model_answer":"Predict outcomes [p. 2]"}]}'
        with patch("agents.viva_agent.get_context", return_value=([], "Paper context [p. 2]")), patch(
                "agents.viva_agent.invoke_lcel", return_value=response):
            questions = generate_questions("paper", "paper.pdf", "Easy", 1)
        self.assertEqual(questions[0]["question"], "What is the objective?")

    def test_evaluate_answer_preserves_score_contract(self):
        response = '{"correctness":8,"relevance":7,"completeness":6,"score":7,"feedback":"Good","strengths":["Clear"],"missing_concepts":[]}'
        with patch("agents.viva_agent.get_context", return_value=([], "Paper context")), patch(
                "agents.viva_agent.invoke_lcel", return_value=response):
            result = evaluate_answer("paper", "Why?", "Expected", "My answer")
        self.assertEqual(result["score"], 7.0)
