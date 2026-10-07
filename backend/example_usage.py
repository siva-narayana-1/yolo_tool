"""
Example usage of the optimized segmentation API with multi-user support.
Run this after starting the FastAPI backend.
"""

import asyncio
import httpx
import json
from typing import List

BASE_URL = "http://127.0.0.1:8000/api"


class SegmentationClient:
    def __init__(self, base_url: str = BASE_URL):
        self.base_url = base_url
        self.client = None
        self.user_id = None

    async def __aenter__(self):
        self.client = httpx.AsyncClient()
        return self

    async def __aexit__(self, *args):
        await self.client.aclose()

    async def create_session(self):
        """Create a new user session"""
        response = await self.client.post(f"{self.base_url}/user/session")
        response.raise_for_status()
        data = response.json()
        self.user_id = data["user_id"]
        print(f"✓ Created user session: {self.user_id}")
        return self.user_id

    async def infer_with_bbox(
        self,
        image_name: str,
        bbox: List[float],
        variant: str = "base",
        return_top_k: int = 1
    ):
        """Run inference with bounding box prompt"""
        payload = {
            "image_name": image_name,
            "bbox": bbox,
            "variant": variant,
            "return_top_k": return_top_k,
            "user_id": self.user_id
        }

        response = await self.client.post(
            f"{self.base_url}/inference/sam",
            json=payload
        )
        response.raise_for_status()
        return response.json()

    async def infer_with_points(
        self,
        image_name: str,
        points: List[dict],
        variant: str = "base",
        return_top_k: int = 1
    ):
        """Run inference with point prompts"""
        payload = {
            "image_name": image_name,
            "points": points,
            "variant": variant,
            "return_top_k": return_top_k,
            "user_id": self.user_id
        }

        response = await self.client.post(
            f"{self.base_url}/inference/sam",
            json=payload
        )
        response.raise_for_status()
        return response.json()

    async def get_stats(self):
        """Get comprehensive statistics"""
        response = await self.client.get(f"{self.base_url}/stats/all")
        response.raise_for_status()
        return response.json()

    async def clear_models(self):
        """Clear cached models to free memory"""
        response = await self.client.post(f"{self.base_url}/memory/clear")
        response.raise_for_status()
        return response.json()


async def example_1_basic_inference():
    """Example 1: Basic inference with bounding box"""
    print("\n" + "="*60)
    print("Example 1: Basic Bbox Inference (Fast)")
    print("="*60)

    async with SegmentationClient() as client:
        await client.create_session()

        result = await client.infer_with_bbox(
            image_name="image.jpg",
            bbox=[0.2, 0.2, 0.8, 0.8],
            variant="base"  # Fast
        )

        print(f"Queue Status: {result['queue_status']}")
        print(f"Confidence: {result['confidence']:.2%}")
        print(f"Alternative masks available: {result['alternatives']}")
        print(f"Polygon points: {len(result['polygon'])}")


async def example_2_multiple_candidates():
    """Example 2: Get multiple mask candidates"""
    print("\n" + "="*60)
    print("Example 2: Multiple Mask Candidates")
    print("="*60)

    async with SegmentationClient() as client:
        await client.create_session()

        result = await client.infer_with_bbox(
            image_name="image.jpg",
            bbox=[0.1, 0.1, 0.9, 0.9],
            variant="large",  # High accuracy
            return_top_k=3  # Get top 3 masks
        )

        print(f"Best mask confidence: {result['confidence']:.2%}")
        print(f"Total candidates generated: {result['total_candidates']}")

        if "alternative_masks" in result:
            for i, alt in enumerate(result["alternative_masks"], 1):
                print(f"  Alternative {i} confidence: {alt['confidence']:.2%}")


async def example_3_point_prompts():
    """Example 3: Point-based prompts (foreground/background)"""
    print("\n" + "="*60)
    print("Example 3: Point Prompts (Foreground + Background)")
    print("="*60)

    async with SegmentationClient() as client:
        await client.create_session()

        points = [
            {"x": 0.5, "y": 0.5, "label": 1},  # Foreground (label=1)
            {"x": 0.2, "y": 0.2, "label": 0},  # Background (label=0)
        ]

        result = await client.infer_with_points(
            image_name="image.jpg",
            points=points,
            variant="base"
        )

        print(f"Segmentation from points completed")
        print(f"Confidence: {result['confidence']:.2%}")
        print(f"Polygon points: {len(result['polygon'])}")


async def example_4_model_variants():
    """Example 4: Compare model variants (speed vs accuracy)"""
    print("\n" + "="*60)
    print("Example 4: Model Variants Comparison")
    print("="*60)

    variants = ["small", "base", "large"]

    async with SegmentationClient() as client:
        await client.create_session()

        for variant in variants:
            try:
                result = await client.infer_with_bbox(
                    image_name="image.jpg",
                    bbox=[0.2, 0.2, 0.8, 0.8],
                    variant=variant
                )
                print(f"{variant:8} → Confidence: {result['confidence']:.2%}, " +
                      f"Polygon points: {len(result['polygon'])}")
            except Exception as e:
                print(f"{variant:8} → Error: {e}")


async def example_5_multi_user_simulation():
    """Example 5: Simulate multiple users (demonstrates queuing)"""
    print("\n" + "="*60)
    print("Example 5: Multi-User Simulation (Request Queuing)")
    print("="*60)

    async def user_workflow(user_num: int):
        async with SegmentationClient() as client:
            await client.create_session()
            print(f"  User {user_num}: Starting inference...")

            result = await client.infer_with_bbox(
                image_name="image.jpg",
                bbox=[0.2, 0.2, 0.8, 0.8],
                variant="base"
            )

            status = result.get("queue_status", "unknown")
            print(f"  User {user_num}: {status.upper()} " +
                  f"(confidence: {result['confidence']:.2%})")

            return result

    # Simulate 5 concurrent users
    results = await asyncio.gather(
        user_workflow(1),
        user_workflow(2),
        user_workflow(3),
        user_workflow(4),
        user_workflow(5),
        return_exceptions=True
    )

    print(f"\nProcessed {len(results)} users")
    print("Note: With max_concurrent=3, some users are queued")


async def example_6_monitoring():
    """Example 6: Monitor system statistics"""
    print("\n" + "="*60)
    print("Example 6: System Monitoring & Statistics")
    print("="*60)

    async with SegmentationClient() as client:
        await client.create_session()

        stats = await client.get_stats()

        print(f"\nActive Sessions: {stats['sessions']['active']}")
        if stats['sessions']['active'] > 0:
            print("Sessions:")
            for user_id, session_info in stats['sessions']['details'].items():
                print(f"  {user_id[:8]}... → Inferences: {session_info['inferences']}")

        print(f"\nInference Queue:")
        print(f"  Active requests: {stats['inference']['active_requests']}")
        print(f"  Pending requests: {stats['inference']['pending_requests']}")
        print(f"  Cached models: {', '.join(stats['inference']['cached_models'])}")


async def example_7_memory_management():
    """Example 7: Memory management"""
    print("\n" + "="*60)
    print("Example 7: Memory Management")
    print("="*60)

    async with SegmentationClient() as client:
        await client.create_session()

        # Check current state
        stats = await client.get_stats()
        print(f"Before clear - Cached models: {stats['inference']['cached_models']}")

        # Clear models
        result = await client.clear_models()
        print(f"Action: {result['message']}")

        # Check after
        stats = await client.get_stats()
        print(f"After clear - Cached models: {stats['inference']['cached_models']}")


async def main():
    """Run all examples"""
    print("\n")
    print("╔" + "="*58 + "╗")
    print("║" + " "*10 + "Optimized Segmentation API - Examples" + " "*10 + "║")
    print("╚" + "="*58 + "╝")

    try:
        # These require an actual image in the dataset
        # Uncomment to run:
        # await example_1_basic_inference()
        # await example_2_multiple_candidates()
        # await example_3_point_prompts()
        # await example_4_model_variants()

        # These demonstrate features without needing actual images
        await example_5_multi_user_simulation()
        await example_6_monitoring()
        await example_7_memory_management()

    except httpx.ConnectError:
        print("\n❌ Cannot connect to backend.")
        print("   Make sure to run: python backend/main.py")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())
