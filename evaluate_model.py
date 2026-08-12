# evaluate_model.py
import argparse
import json
import requests
from sklearn.metrics import f1_score, mean_absolute_error
from scipy.stats import spearmanr

def evaluate_model(test_file: str, model_name: str, ollama_url: str = "http://localhost:11434"):
    """Evaluate model performance on held-out JSONL test dataset."""
    print(f"Evaluating model '{model_name}' using test set '{test_file}'...")
    
    with open(test_file, "r", encoding="utf-8") as f:
        samples = [json.loads(line) for line in f if line.strip()]

    predicted_scores, true_scores = [], []
    json_parse_failures = 0
    total_samples = len(samples)

    for i, sample in enumerate(samples):
        try:
            response = requests.post(f"{ollama_url.rstrip('/')}/api/chat", json={
                "model": model_name,
                "messages": sample["messages"][:2],  # system + user only
                "format": "json",
                "stream": False
            }, timeout=30.0)
            
            content = response.json().get("message", {}).get("content", "")
            pred = json.loads(content)
            true = json.loads(sample["messages"][2]["content"])
            
            if "technical_score" in true:
                predicted_scores.append(pred.get("technical_score", 0))
                true_scores.append(true.get("technical_score", 0))
        except (json.JSONDecodeError, requests.RequestException) as e:
            json_parse_failures += 1

    results = {
        "total_samples": total_samples,
        "valid_json_responses": total_samples - json_parse_failures,
        "json_compliance_rate": (total_samples - json_parse_failures) / max(1, total_samples) * 100
    }

    if predicted_scores and true_scores:
        results["MAE"] = float(mean_absolute_error(true_scores, predicted_scores))
        rho, _ = spearmanr(true_scores, predicted_scores)
        results["Spearman_rho"] = float(rho)

    print("\n--- Evaluation Results ---")
    print(json.dumps(results, indent=2))
    return results

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate fine-tuned interview model.")
    parser.add_argument("--model", default="interview-qwen3.5-9b", help="Ollama model name")
    parser.add_argument("--test-set", default="data/interview_test.jsonl", help="Path to JSONL test set")
    parser.add_argument("--ollama-url", default="http://localhost:11434", help="Ollama server URL")
    args = parser.parse_args()
    
    evaluate_model(args.test_set, args.model, args.ollama_url)
