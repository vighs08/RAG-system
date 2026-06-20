"""
CLI interface for RAG Vulnerability Assessment System
Interactive command-line interface for testing and management
"""
import logging
import json
import sys
from pathlib import Path
from src.document_processor import DocumentProcessor
from src.vector_store import VectorStore
from src.workflow import VulnerabilityAssessmentWorkflow
from config.settings import PDF_DATA_DIR, VECTOR_DB_PATH, EMBEDDING_MODEL

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class VulnerabilityAssessmentCLI:
    """Interactive CLI for RAG system"""
    
    def __init__(self):
        logger.info("Initializing system...")
        self.vector_store = VectorStore(db_path=VECTOR_DB_PATH, embedding_model=EMBEDDING_MODEL)
        self.workflow = VulnerabilityAssessmentWorkflow(self.vector_store)
        self.doc_processor = DocumentProcessor(PDF_DATA_DIR)
    
    def print_menu(self):
        """Print main menu"""
        print("\n" + "=" * 70)
        print("AI-POWERED VULNERABILITY ASSESSMENT ASSISTANT")
        print("=" * 70)
        print("\n1. Assess Code/Configuration")
        print("2. Batch Assessment")
        print("3. Search Documentation")
        print("4. System Statistics")
        print("5. Manage Documents (CRUD)")
        print("6. View Assessment History")
        print("7. Exit")
        print("\n" + "-" * 70)
    
    def assess_single(self):
        """Single vulnerability assessment"""
        print("\n[VULNERABILITY ASSESSMENT]")
        print("Enter code/configuration/infrastructure to assess (or 'quit' to cancel):")
        print("(Paste multiple lines, then enter a blank line when done)")
        
        lines = []
        while True:
            try:
                line = input()
                if line.lower() == 'quit':
                    return
                if line == "":
                    if lines:
                        break
                else:
                    lines.append(line)
            except EOFError:
                break
        
        user_input = "\n".join(lines)
        
        print("\n⏳ Processing assessment...")
        result = self.workflow.assess_vulnerability(user_input)
        
        self._print_assessment_result(result)
    
    def batch_assessment(self):
        """Batch assessment of multiple items"""
        print("\n[BATCH ASSESSMENT]")
        
        num_items = input("How many items to assess? ").strip()
        try:
            num_items = int(num_items)
        except ValueError:
            print("Invalid number")
            return
        
        submissions = []
        for i in range(num_items):
            print(f"\nItem {i+1}/{num_items}:")
            print("Enter submission (or 'skip' to skip):")
            
            lines = []
            while True:
                try:
                    line = input()
                    if line.lower() == 'skip':
                        break
                    if line == "":
                        if lines:
                            break
                    else:
                        lines.append(line)
                except EOFError:
                    break
            
            if lines:
                submissions.append({"input": "\n".join(lines)})
        
        if not submissions:
            print("No submissions to process")
            return
        
        print(f"\n⏳ Processing {len(submissions)} assessments...")
        result = self.workflow.batch_assess(submissions)
        
        print(f"\n✓ Batch complete: {result['batch_id']}")
        print(f"  Total: {result['total_submissions']}")
        print(f"  Critical: {result['summary']['critical']}")
        print(f"  High: {result['summary']['high']}")
        print(f"  Medium: {result['summary']['medium']}")
        print(f"  Low: {result['summary']['low']}")
    
    def search_documentation(self):
        """Search vector database"""
        print("\n[SEARCH DOCUMENTATION]")
        query = input("Enter search query: ").strip()
        
        if not query:
            print("Empty query")
            return
        
        print("\n⏳ Searching...")
        result = self.vector_store.search(query, top_k=10)
        
        if result["status"] != "success":
            print(f"Search failed: {result.get('message')}")
            return
        
        results = result.get("results", [])
        print(f"\n✓ Found {len(results)} results:\n")
        
        for r in results:
            print(f"[{r['rank']}] Score: {r['similarity_score']:.4f}")
            print(f"    Source: {r['metadata'].get('source')}, Page {r['metadata'].get('page')}")
            print(f"    {r['text'][:200]}...")
            print()
    
    def system_stats(self):
        """Display system statistics"""
        print("\n[SYSTEM STATISTICS]")
        
        stats = self.workflow.get_system_stats()
        
        print("\nVector Store:")
        vs = stats.get("vector_store", {})
        print(f"  Total Documents: {vs.get('total_documents')}")
        print(f"  Collection: {vs.get('collection_name')}")
        print(f"  Embedding Model: {vs.get('embedding_model')}")
        
        print("\nAssessments:")
        print(f"  Total: {stats.get('total_assessments')}")
        print(f"  Completed: {stats.get('recent_assessments')}")
        
        print("\nLLM Providers:")
        llm_status = stats.get("llm_provider_status", {})
        print(f"  OpenAI: {llm_status.get('openai')}")
        print(f"  Anthropic: {llm_status.get('anthropic')}")
    
    def manage_documents(self):
        """Document management (CRUD)"""
        print("\n[DOCUMENT MANAGEMENT]")
        print("1. List all documents")
        print("2. Update document page")
        print("3. Delete document")
        print("4. Back to main menu")
        
        choice = input("\nSelect option: ").strip()
        
        if choice == "1":
            stats = self.vector_store.get_collection_stats()
            print(f"\n✓ Total documents in store: {stats.get('total_documents')}")
        
        elif choice == "2":
            doc_id = input("Document ID: ").strip()
            page_num = input("Page number: ").strip()
            print("Enter new content (end with blank line):")
            lines = []
            while True:
                line = input()
                if line == "":
                    break
                lines.append(line)
            
            new_content = "\n".join(lines)
            result = self.workflow.update_document(doc_id, new_content, int(page_num))
            print(f"\n{result}")
        
        elif choice == "3":
            doc_id = input("Document ID to delete: ").strip()
            confirm = input(f"Delete all pages of {doc_id}? (yes/no): ").strip().lower()
            if confirm == "yes":
                result = self.workflow.delete_document(doc_id)
                print(f"\n{result}")
    
    def view_history(self):
        """View assessment history"""
        print("\n[ASSESSMENT HISTORY]")
        
        history = self.workflow.get_assessment_history(limit=20)
        
        if not history:
            print("No assessments yet")
            return
        
        print(f"\nTotal assessments: {len(history)}\n")
        
        for i, assessment in enumerate(history, 1):
            print(f"{i}. ID: {assessment.get('assessment_id')}")
            print(f"   Status: {assessment.get('status')}")
            print(f"   Timestamp: {assessment.get('timestamp')}")
            
            if assessment.get("status") == "completed":
                vulns = assessment.get("assessment", {}).get("vulnerabilities", [])
                print(f"   Vulnerabilities found: {len(vulns)}")
            
            print()
    
    def _print_assessment_result(self, result: dict):
        """Print formatted assessment result"""
        print("\n" + "=" * 70)
        print("ASSESSMENT RESULT")
        print("=" * 70)
        
        print(f"\nAssessment ID: {result.get('assessment_id')}")
        print(f"Status: {result.get('status')}")
        print(f"Timestamp: {result.get('timestamp')}")
        
        if result.get("status") == "rejected":
            print(f"\n✗ Assessment rejected: {result.get('error')}")
            return
        
        stages = result.get("stages", {})
        print("\n[PROCESSING STAGES]")
        for stage, info in stages.items():
            status = info.get("status", "unknown")
            print(f"  {stage}: {status}")
            if "error" in info:
                print(f"    Error: {info['error']}")
        
        if result.get("status") == "completed":
            assessment = result.get("assessment", {})
            
            print("\n[ASSESSMENT RESULTS]")
            print(f"Summary: {assessment.get('summary', 'N/A')}")
            
            vulns = assessment.get("vulnerabilities", [])
            print(f"\nVulnerabilities Found: {len(vulns)}")
            
            for vuln in vulns[:5]:  # Show first 5
                print(f"\n  • {vuln.get('name')}")
                print(f"    Severity: {vuln.get('severity')} (CVSS: {vuln.get('cvss_score')})")
                print(f"    Description: {vuln.get('description', 'N/A')[:100]}...")
            
            if len(vulns) > 5:
                print(f"\n  ... and {len(vulns) - 5} more vulnerabilities")
            
            citations = assessment.get("citations", [])
            if citations:
                print(f"\nCitations: {len(citations)} references")
                for cite in citations[:3]:
                    print(f"  - {cite.get('document')}, page {cite.get('page')}")
        
        print("\n" + "=" * 70 + "\n")
    
    def run(self):
        """Run CLI interface"""
        print("\n✓ System initialized successfully")
        
        while True:
            self.print_menu()
            choice = input("Select option (1-7): ").strip()
            
            if choice == "1":
                self.assess_single()
            elif choice == "2":
                self.batch_assessment()
            elif choice == "3":
                self.search_documentation()
            elif choice == "4":
                self.system_stats()
            elif choice == "5":
                self.manage_documents()
            elif choice == "6":
                self.view_history()
            elif choice == "7":
                print("\nGoodbye!")
                break
            else:
                print("Invalid option")


if __name__ == "__main__":
    try:
        cli = VulnerabilityAssessmentCLI()
        cli.run()
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Error: {str(e)}")
        sys.exit(1)
