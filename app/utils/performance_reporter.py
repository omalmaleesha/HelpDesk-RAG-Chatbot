from pathlib import Path
from datetime import datetime


class PerformanceReporter:

    REPORT_DIR = Path("metrics")
    REPORT_FILE = REPORT_DIR / "performance_report.txt"

    @staticmethod
    def create_report_file():
        """
        Create metrics directory and report file
        if they don't already exist.
        """

        PerformanceReporter.REPORT_DIR.mkdir(
            parents=True,
            exist_ok=True
        )

        if not PerformanceReporter.REPORT_FILE.exists():
            PerformanceReporter.REPORT_FILE.touch()

    @staticmethod
    def write(result):
        """
        Append one RAG performance report to the TXT file.
        """

        PerformanceReporter.create_report_file()

        timestamp = datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        metrics = result.get("metrics", {})

        lines = []

        lines.append("")
        lines.append("=" * 70)
        lines.append("RAG PERFORMANCE REPORT")
        lines.append("=" * 70)

        # --------------------------------------------------
        # General
        # --------------------------------------------------

        lines.append(
            f"Timestamp       : {timestamp}"
        )

        lines.append(
            f"Query           : {result.get('query', 'N/A')}"
        )

        # --------------------------------------------------
        # Cache
        # --------------------------------------------------

        lines.append("")
        lines.append("CACHE")
        lines.append("-" * 70)

        lines.append(
            f"Cache Hit       : {result.get('cache_hit', False)}"
        )

        lines.append(
            f"Source          : {result.get('source', 'RAG pipeline')}"
        )

        # --------------------------------------------------
        # Timing
        # --------------------------------------------------

        lines.append("")
        lines.append("TIMING")
        lines.append("-" * 70)

        if metrics:

            lines.append(
                f"{'Stage':<35}{'Time (s)':>15}"
            )

            lines.append("-" * 50)

            for stage, duration in metrics.items():

                lines.append(
                    f"{stage:<35}"
                    f"{duration:>15.3f}"
                )

        else:

            lines.append(
                "No timing metrics available."
            )

        lines.append("-" * 70)

        lines.append(
            f"{'TOTAL':<35}"
            f"{result.get('total_time', 0):>14.3f}s"
        )

        # --------------------------------------------------
        # Retrieval
        # --------------------------------------------------

        lines.append("")
        lines.append("RETRIEVAL")
        lines.append("-" * 70)

        lines.append(
            f"Retrieved Docs  : "
            f"{result.get('retrieved_docs', 0)}"
        )

        lines.append(
            f"Reranked Docs   : "
            f"{result.get('reranked_docs', 0)}"
        )

        # --------------------------------------------------
        # LLM
        # --------------------------------------------------

        lines.append("")
        lines.append("LLM")
        lines.append("-" * 70)

        lines.append(
            f"LLM Calls       : "
            f"{result.get('llm_calls', 0)}"
        )

        # --------------------------------------------------
        # Quality
        # --------------------------------------------------

        lines.append("")
        lines.append("QUALITY")
        lines.append("-" * 70)

        lines.append(
            f"Verified        : "
            f"{result.get('verified_correct', False)}"
        )

        lines.append(
            f"Human Agent     : "
            f"{'Yes' if result.get('human_answer') else 'No'}"
        )

        # --------------------------------------------------
        # End
        # --------------------------------------------------

        lines.append("")
        lines.append("=" * 70)
        lines.append("END OF REPORT")
        lines.append("=" * 70)
        lines.append("")

        report = "\n".join(lines)

        with PerformanceReporter.REPORT_FILE.open(
            "a",
            encoding="utf-8"
        ) as file:

            file.write(report)

        return PerformanceReporter.REPORT_FILE