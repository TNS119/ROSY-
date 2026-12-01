import asyncio
import time
import tempfile
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.memory.vector_store import SemanticVectorStore

async def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        store = SemanticVectorStore(persist_dir=tmpdir, collection_name="bench_onnx")
        await store.initialize()
        
        # Populate 20 memories
        for i in range(20):
            await store.add_memory(
                memory_id=f"mem_{i}",
                text=f"User prefers setting #{i} for voice volume, mic threshold, and screen resolution.",
                metadata={"user_id": "test_bench", "category": "preference", "importance": 7}
            )
            
        # Warmup query
        await store.search_memories("voice volume preference", top_k=3, user_id="test_bench")
        
        # Benchmark 10 consecutive searches
        latencies = []
        for _ in range(10):
            t0 = time.perf_counter()
            results = await store.search_memories("voice volume preference", top_k=3, user_id="test_bench")
            t1 = time.perf_counter()
            latencies.append((t1 - t0) * 1000)
            
        avg_lat = sum(latencies) / len(latencies)
        min_lat = min(latencies)
        max_lat = max(latencies)
        print(f"BENCHMARK RESULTS: Avg={avg_lat:.2f}ms | Min={min_lat:.2f}ms | Max={max_lat:.2f}ms")
        print(f"Top result: {results[0]['text'][:50]} (similarity: {results[0]['similarity']})")
        await store.close()

if __name__ == "__main__":
    asyncio.run(main())
