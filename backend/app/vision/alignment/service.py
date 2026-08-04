from typing import Any

import cv2
import numpy as np


class AlignmentService:
    """Global PCB alignment — locates the board in the frame and warps to reference space."""

    def __init__(self, config: dict[str, Any] | None = None):
        self.config = config or {}
        self.method = self.config.get("method", "template_matching")
        self.min_match_score = float(self.config.get("min_match_score", 0.45))

    def align(
        self,
        captured: np.ndarray,
        reference: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray | None, bool, str]:
        if captured is None or reference is None:
            return captured, None, False, "Imagem capturada ou referência ausente"

        ref_h, ref_w = reference.shape[:2]

        if self.method == "none":
            resized = self._resize_to_reference(captured, ref_w, ref_h)
            identity = np.eye(2, 3, dtype=np.float32)
            return resized, identity, True, "Alinhamento desabilitado"

        fiducials = self.config.get("fiducials") or []
        if len(fiducials) >= 2 or self.method == "fiducials":
            aligned, matrix, ok, msg = self._align_fiducials(captured, reference)
            if ok and matrix is not None:
                return aligned, matrix, True, msg

        # 1) ORB feature matching (handles translation, rotation, scale)
        aligned, matrix, ok, msg = self._align_orb(captured, reference)
        if ok and matrix is not None:
            return aligned, matrix, True, msg

        # 2) Multi-scale template matching — finds board even if offset/scaled
        aligned, matrix, ok, msg = self._align_template(captured, reference)
        if ok and matrix is not None:
            return aligned, matrix, True, msg

        # 3) Fallback: resize only
        resized = self._resize_to_reference(captured, ref_w, ref_h)
        identity = np.eye(2, 3, dtype=np.float32)
        return resized, identity, True, "Placa não localizada — usando redimensionamento"

    def _resize_to_reference(self, captured: np.ndarray, ref_w: int, ref_h: int) -> np.ndarray:
        if captured.shape[1] == ref_w and captured.shape[0] == ref_h:
            return captured
        return cv2.resize(captured, (ref_w, ref_h), interpolation=cv2.INTER_LINEAR)

    def _extract_patch(self, gray: np.ndarray, cx: int, cy: int, radius: int) -> np.ndarray | None:
        h, w = gray.shape[:2]
        x1 = max(0, cx - radius)
        y1 = max(0, cy - radius)
        x2 = min(w, cx + radius)
        y2 = min(h, cy + radius)
        if x2 - x1 < 8 or y2 - y1 < 8:
            return None
        return gray[y1:y2, x1:x2]

    def _align_fiducials(
        self, captured: np.ndarray, reference: np.ndarray
    ) -> tuple[np.ndarray | None, np.ndarray | None, bool, str]:
        fiducials = self.config.get("fiducials") or []
        if len(fiducials) < 2:
            return None, None, False, "Mínimo 2 pontos de referência"

        ref_h, ref_w = reference.shape[:2]
        ref_gray = cv2.cvtColor(reference, cv2.COLOR_BGR2GRAY)
        cap_gray = cv2.cvtColor(captured, cv2.COLOR_BGR2GRAY)
        patch_radius = int(self.config.get("fiducial_patch_size", 30))
        min_score = float(self.config.get("fiducial_match_score", 0.55))

        ref_pts: list[list[float]] = []
        cap_pts: list[list[float]] = []

        for fid in fiducials:
            cx, cy = int(fid["x"]), int(fid["y"])
            patch = self._extract_patch(ref_gray, cx, cy, patch_radius)
            if patch is None or patch.shape[0] >= cap_gray.shape[0] or patch.shape[1] >= cap_gray.shape[1]:
                continue
            result = cv2.matchTemplate(cap_gray, patch, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(result)
            if max_val < min_score:
                continue
            cap_x = max_loc[0] + patch.shape[1] / 2
            cap_y = max_loc[1] + patch.shape[0] / 2
            ref_pts.append([float(cx), float(cy)])
            cap_pts.append([cap_x, cap_y])

        if len(ref_pts) < 2:
            return None, None, False, f"Apenas {len(ref_pts)} fiducial(is) encontrado(s)"

        ref_arr = np.float32(ref_pts).reshape(-1, 1, 2)
        cap_arr = np.float32(cap_pts).reshape(-1, 1, 2)

        matrix, inliers = cv2.estimateAffinePartial2D(
            ref_arr, cap_arr, method=cv2.RANSAC, ransacReprojThreshold=4.0
        )
        if matrix is None:
            return None, None, False, "Não foi possível estimar rotação/posição"

        inlier_count = int(np.sum(inliers)) if inliers is not None else len(ref_pts)
        aligned = cv2.warpAffine(captured, matrix, (ref_w, ref_h), flags=cv2.INTER_LINEAR)
        return aligned, matrix, True, f"Placa alinhada via {inlier_count} pontos (rotação OK)"

    def _align_orb(
        self, captured: np.ndarray, reference: np.ndarray
    ) -> tuple[np.ndarray | None, np.ndarray | None, bool, str]:
        ref_h, ref_w = reference.shape[:2]
        ref_gray = cv2.cvtColor(reference, cv2.COLOR_BGR2GRAY)
        cap_gray = cv2.cvtColor(captured, cv2.COLOR_BGR2GRAY)

        orb = cv2.ORB_create(nfeatures=3000, scaleFactor=1.2, nlevels=8)
        kp_ref, des_ref = orb.detectAndCompute(ref_gray, None)
        kp_cap, des_cap = orb.detectAndCompute(cap_gray, None)

        if des_ref is None or des_cap is None or len(kp_ref) < 8 or len(kp_cap) < 8:
            return None, None, False, "Poucos features ORB"

        bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)
        matches = bf.knnMatch(des_cap, des_ref, k=2)
        good = [m for m, n in matches if m.distance < 0.75 * n.distance]

        if len(good) < 8:
            return None, None, False, "Poucas correspondências ORB"

        cap_pts = np.float32([kp_cap[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
        ref_pts = np.float32([kp_ref[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)

        # M maps reference (dst) coords -> capture (src) coords for warpAffine sampling
        matrix, inliers = cv2.estimateAffinePartial2D(
            ref_pts, cap_pts, method=cv2.RANSAC, ransacReprojThreshold=5.0
        )
        if matrix is None:
            return None, None, False, "Matriz afim não estimada"

        inlier_ratio = float(np.sum(inliers)) / len(good) if inliers is not None else 0
        if inlier_ratio < 0.25:
            return None, None, False, f"Alinhamento ORB instável ({inlier_ratio:.0%})"

        aligned = cv2.warpAffine(captured, matrix, (ref_w, ref_h), flags=cv2.INTER_LINEAR)
        return aligned, matrix, True, f"Placa alinhada via ORB ({inlier_ratio:.0%} inliers)"

    def _align_template(
        self, captured: np.ndarray, reference: np.ndarray
    ) -> tuple[np.ndarray | None, np.ndarray | None, bool, str]:
        ref_gray = cv2.cvtColor(reference, cv2.COLOR_BGR2GRAY)
        cap_gray = cv2.cvtColor(captured, cv2.COLOR_BGR2GRAY)
        ref_h, ref_w = ref_gray.shape

        best_score = -1.0
        best_scale = 1.0
        best_loc = (0, 0)

        for scale in (0.35, 0.5, 0.65, 0.8, 1.0, 1.2, 1.5):
            tw = max(32, int(ref_w * scale))
            th = max(32, int(ref_h * scale))
            if tw >= cap_gray.shape[1] - 10 or th >= cap_gray.shape[0] - 10:
                continue
            tmpl = cv2.resize(ref_gray, (tw, th), interpolation=cv2.INTER_AREA)
            result = cv2.matchTemplate(cap_gray, tmpl, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(result)
            if max_val > best_score:
                best_score = max_val
                best_scale = scale
                best_loc = max_loc

        if best_score < self.min_match_score:
            return None, None, False, f"Placa não encontrada (score={best_score:.2f})"

        tx, ty = best_loc
        s = best_scale
        # warpAffine: dst(ref) pixel -> src(capture) pixel: src = M @ dst
        matrix = np.array([[s, 0, tx], [0, s, ty]], dtype=np.float32)
        aligned = cv2.warpAffine(captured, matrix, (ref_w, ref_h), flags=cv2.INTER_LINEAR)
        return aligned, matrix, True, f"Placa localizada (score={best_score:.2f}, escala={s:.2f})"

    @staticmethod
    def _transform_point(matrix: np.ndarray, x: float, y: float) -> tuple[float, float]:
        """Map reference-space point to capture-space (warpAffine sampling matrix)."""
        pt = matrix @ np.array([x, y, 1.0], dtype=np.float32)
        return float(pt[0]), float(pt[1])

    @staticmethod
    def _matrix_angle_deg(matrix: np.ndarray | None) -> float:
        if matrix is None:
            return 0.0
        return float(np.degrees(np.arctan2(matrix[1, 0], matrix[0, 0])))

    @staticmethod
    def _roi_corners_ref(geometry: dict[str, Any]) -> list[tuple[float, float]]:
        x = float(geometry.get("x", 0))
        y = float(geometry.get("y", 0))
        w = float(geometry.get("width", 0))
        h = float(geometry.get("height", 0))
        rot = float(geometry.get("rotation", 0))
        if abs(rot) < 0.01:
            return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
        cx, cy = x + w / 2, y + h / 2
        rad = np.radians(rot)
        cos_r, sin_r = np.cos(rad), np.sin(rad)
        corners = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
        out: list[tuple[float, float]] = []
        for px, py in corners:
            dx, dy = px - cx, py - cy
            out.append((cx + dx * cos_r - dy * sin_r, cy + dx * sin_r + dy * cos_r))
        return out

    def compute_overlay(
        self,
        captured: np.ndarray,
        reference: np.ndarray,
        rois: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Detect board pose and project ROIs onto the live capture frame."""
        _, matrix, ok, msg = self.align(captured, reference)
        cap_h, cap_w = captured.shape[:2]
        ref_h, ref_w = reference.shape[:2]
        has_pose = ok and matrix is not None

        board_corners: list[dict[str, float]] = []
        if has_pose:
            ref_board = [(0, 0), (ref_w, 0), (ref_w, ref_h), (0, ref_h)]
            board_corners = [
                {"x": p[0], "y": p[1]}
                for p in (self._transform_point(matrix, x, y) for x, y in ref_board)
            ]

        roi_overlays: list[dict[str, Any]] = []
        for roi in rois:
            geom = roi.get("geometry") or roi
            ref_corners = self._roi_corners_ref(geom)
            if has_pose:
                cap_corners = [self._transform_point(matrix, x, y) for x, y in ref_corners]
            else:
                cap_corners = ref_corners
            roi_overlays.append({
                "id": roi.get("id"),
                "name": roi.get("name", ""),
                "color": roi.get("color", "#2F8FFF"),
                "corners": [{"x": c[0], "y": c[1]} for c in cap_corners],
            })

        return {
            "aligned": has_pose,
            "message": msg,
            "rotation_deg": round(self._matrix_angle_deg(matrix), 1),
            "capture_width": cap_w,
            "capture_height": cap_h,
            "board_corners": board_corners,
            "rois": roi_overlays,
        }

    def transform_roi_geometry(
        self,
        geometry: dict[str, Any],
        matrix: np.ndarray | None,
    ) -> dict[str, Any]:
        # After warp to reference space, ROIs stay in reference coordinates
        return geometry
