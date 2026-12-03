import json

from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Sync free Groq/OpenRouter models into the catalogue (ranked by strength)."

    def add_arguments(self, parser):
        parser.add_argument("--reset-scores", action="store_true", help="Re-apply curated seed scores")

    def handle(self, *args, **options):
        from apps.ai.catalog import seed_models, sync_all
        from apps.ai.router import ranked_candidates

        if options["reset_scores"]:
            seed_models(force=True)
        result = sync_all()
        self.stdout.write(json.dumps(result, indent=2))
        self.stdout.write(self.style.SUCCESS("\nFallback order (strongest first):"))
        for index, cand in enumerate(ranked_candidates()[:40], 1):
            self.stdout.write(f"{index:>2}. [{cand.provider:<10}] {cand.model_id}  (score {cand.score})")
