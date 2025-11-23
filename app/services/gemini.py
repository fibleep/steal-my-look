import base64
import json
import re
import time
from io import BytesIO
from PIL import Image
from google import genai
from google.genai import types

from app.config import get_settings
from app.models import ClothingSegment, SegmentationResult, PipelineLog


class GeminiSegmentationService:
    def __init__(self):
        settings = get_settings()
        self.client = genai.Client(api_key=settings.gemini_api_key)
        self.model = "gemini-2.5-flash"

    def _log(self, logs: list[PipelineLog] | None, step: str, status: str, message: str, data: dict | None = None):

        print(f"[GEMINI] [{status.upper()}] {step}: {message}")

    def _parse_json_resilient(self, text: str, logs: list[PipelineLog] | None) -> list | None:


        try:
            result = json.loads(text)
            self._log(logs, "gemini_json", "success", f"Parsed {len(result)} detections")
            return result
        except json.JSONDecodeError:
            pass


        cleaned = text


        cleaned = re.sub(r',\s*]', ']', cleaned)
        cleaned = re.sub(r',\s*}', '}', cleaned)


        cleaned = re.sub(r'//[^\n]*', '', cleaned)



        try:
            result = json.loads(cleaned)
            self._log(logs, "gemini_json", "success", f"Parsed {len(result)} detections (after cleanup)")
            return result
        except json.JSONDecodeError:
            pass


        try:
            objects = []

            obj_pattern = re.finditer(r'\{[^{}]+\}', cleaned)
            for match in obj_pattern:
                try:
                    obj = json.loads(match.group())
                    if "label" in obj and "box_2d" in obj:
                        objects.append(obj)
                except json.JSONDecodeError:
                    continue

            if objects:
                self._log(logs, "gemini_json", "success", f"Extracted {len(objects)} detections (fallback parsing)")
                return objects
        except Exception:
            pass

        self._log(logs, "gemini_json", "error", f"Failed to parse JSON after all attempts", {"raw": text[:500]})
        return None

    async def segment_clothing(self, image_base64: str, logs: list[PipelineLog] | None = None) -> SegmentationResult:

        self._log(logs, "gemini_init", "start", f"Starting Gemini segmentation with model: {self.model}")


        image_data = base64.b64decode(image_base64)
        image = Image.open(BytesIO(image_data))
        original_width, original_height = image.size
        self._log(logs, "gemini_image", "info", f"Image decoded: {original_width}x{original_height} pixels", {"width": original_width, "height": original_height})


        max_dim = 2048
        width, height = original_width, original_height
        if max(width, height) > max_dim:
            scale = max_dim / max(width, height)
            width = int(width * scale)
            height = int(height * scale)
            image = image.resize((width, height), Image.Resampling.LANCZOS)

            buffer = BytesIO()
            image.save(buffer, format="JPEG", quality=90)
            image_data = buffer.getvalue()
            self._log(logs, "gemini_resize", "info", f"Resized image to {width}x{height} for Gemini", {"new_width": width, "new_height": height})


        prompt = """Detect all clothing items and accessories worn by the person in this image.

Output a JSON list where each entry contains:
- "box_2d": the 2D bounding box as [y_min, x_min, y_max, x_max] with coordinates normalized from 0 to 1000
- "label": a simple descriptive label like "white t-shirt" or "blue jeans"

Focus only on items the person is actively wearing. Include: shirts, pants, jackets, shoes, hats, watches, belts, bags, sunglasses.

Return ONLY the JSON array, no other text."""

        self._log(logs, "gemini_prompt", "info", "Prompt prepared for clothing detection")


        contents = [
            types.Content(
                role="user",
                parts=[
                    types.Part.from_bytes(data=image_data, mime_type="image/jpeg"),
                    types.Part.from_text(text=prompt),
                ],
            ),
        ]


        config = types.GenerateContentConfig(
            temperature=0.1,
            max_output_tokens=2048,
        )


        self._log(logs, "gemini_api", "start", "Calling Gemini API...")
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=contents,
                config=config,
            )
            self._log(logs, "gemini_api", "success", "Gemini API responded")
        except Exception as e:
            self._log(logs, "gemini_api", "error", f"Gemini API error: {str(e)}", {"error": str(e)})
            return SegmentationResult(segments=[], original_image_base64=image_base64)


        response_text = response.text.strip() if response.text else ""
        print(f"[GEMINI] FULL RAW RESPONSE:\n{response_text}\n")
        self._log(logs, "gemini_response", "info", f"Raw response ({len(response_text)} chars)", {"raw_response": response_text[:1000]})


        json_match = re.search(r'\[.*\]', response_text, re.DOTALL)
        if json_match:
            response_text = json_match.group()
            self._log(logs, "gemini_parse", "info", "Extracted JSON array from response")
        else:
            self._log(logs, "gemini_parse", "error", "No JSON array found in response", {"raw": response_text})
            return SegmentationResult(segments=[], original_image_base64=image_base64)


        detections = self._parse_json_resilient(response_text, logs)
        if detections is None:
            return SegmentationResult(segments=[], original_image_base64=image_base64)


        print(f"[GEMINI] PARSED DETECTIONS: {json.dumps(detections, indent=2)}")


        segments = []
        for i, detection in enumerate(detections):
            label = detection.get("label", "unknown")
            box = detection.get("box_2d", [0, 0, 1000, 1000])


            print(f"[GEMINI] DEBUG: detection {i+1} '{label}' raw box_2d = {box} (type={type(box).__name__})")

            self._log(logs, "gemini_detection", "info", f"Processing detection {i+1}: {label}", {"label": label, "box_raw": box, "box_type": str(type(box))})


            original_box = box
            if isinstance(box, list):

                if len(box) == 1 and isinstance(box[0], list):
                    box = box[0]

                elif len(box) == 2 and isinstance(box[0], list) and isinstance(box[1], list):
                    box = [box[0][0], box[0][1], box[1][0], box[1][1]]

                elif len(box) > 4:
                    print(f"[GEMINI] WARNING: box_2d has {len(box)} elements, truncating to first 4: {box[:4]}")
                    box = box[:4]

            if not isinstance(box, list) or len(box) != 4:
                print(f"[GEMINI] ERROR: Invalid box for '{label}': original={original_box}, after processing={box}")
                self._log(logs, "gemini_crop", "error", f"Invalid box format for {label}, skipping", {"box": box, "original_box": original_box, "type": str(type(box)), "len": len(box) if isinstance(box, list) else "N/A"})
                continue


            try:
                box = [float(v) for v in box]
            except (TypeError, ValueError) as e:
                self._log(logs, "gemini_crop", "error", f"Box values not numeric for {label}, skipping", {"box": box, "error": str(e)})
                continue


            y0 = int(box[0] * original_height / 1000)
            x0 = int(box[1] * original_width / 1000)
            y1 = int(box[2] * original_height / 1000)
            x1 = int(box[3] * original_width / 1000)


            if y0 > y1:
                y0, y1 = y1, y0
            if x0 > x1:
                x0, x1 = x1, x0


            x0, x1 = max(0, x0), min(original_width, x1)
            y0, y1 = max(0, y0), min(original_height, y1)


            if x1 - x0 < 10 or y1 - y0 < 10:
                self._log(logs, "gemini_crop", "error", f"Bounding box too small for {label}, skipping", {"box_pixels": [y0, x0, y1, x1], "size": [x1-x0, y1-y0]})
                continue


            original_image = Image.open(BytesIO(base64.b64decode(image_base64)))
            cropped = original_image.crop((x0, y0, x1, y1))
            crop_width, crop_height = cropped.size
            self._log(logs, "gemini_crop", "success", f"Cropped {label}: {crop_width}x{crop_height}px", {"crop_size": [crop_width, crop_height]})


            buffer = BytesIO()
            cropped.save(buffer, format="JPEG", quality=90)
            cropped_base64 = base64.b64encode(buffer.getvalue()).decode("utf-8")

            segments.append(
                ClothingSegment(
                    label=label,
                    bounding_box=[y0, x0, y1, x1],
                    cropped_image_base64=cropped_base64,
                )
            )

        self._log(logs, "gemini_complete", "success", f"Segmentation complete: {len(segments)} clothing items found", {"count": len(segments)})

        return SegmentationResult(
            segments=segments,
            original_image_base64=image_base64,
        )

    async def rate_style(self, image_base64: str) -> dict:
        image_data = base64.b64decode(image_base64)

        prompt = """{"score": 75, "comment": "Good style."}
Rate outfit 0-100. JSON only. 3-word max comment."""

        contents = [
            types.Content(
                role="user",
                parts=[
                    types.Part.from_bytes(data=image_data, mime_type="image/jpeg"),
                    types.Part.from_text(text=prompt),
                ],
            ),
        ]

        config = types.GenerateContentConfig(
            temperature=0.7,
            max_output_tokens=1024,
        )

        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=contents,
                config=config,
            )


            print(f"[GEMINI] STYLE RATING - Response candidates: {len(response.candidates) if response.candidates else 0}")
            if response.candidates:
                candidate = response.candidates[0]
                print(f"[GEMINI] STYLE RATING - Finish reason: {candidate.finish_reason}")
                if hasattr(candidate, 'safety_ratings'):
                    print(f"[GEMINI] STYLE RATING - Safety ratings: {candidate.safety_ratings}")

            response_text = response.text.strip() if response.text else ""
            print(f"[GEMINI] STYLE RATING RAW: {response_text}")


            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                score = int(result.get("score", 50))
                comment = result.get("comment", "No comment available.")
                return {"score": min(100, max(0, score)), "comment": comment}
            else:
                print(f"[GEMINI] STYLE RATING - No JSON found in response")

        except Exception as e:
            print(f"[GEMINI] Style rating error: {e}")
            import traceback
            traceback.print_exc()


        return {"score": 50, "comment": ""}



_service: GeminiSegmentationService | None = None


def get_gemini_service() -> GeminiSegmentationService:
    global _service
    if _service is None:
        _service = GeminiSegmentationService()
    return _service
