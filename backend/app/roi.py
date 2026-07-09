import cv2
import numpy as np

def extract_ecg_roi(image_bytes: bytes) -> bytes:
    """
    Detects the ECG grid region (ROI) in the image bytes, crops the image to that region,
    and returns the cropped image bytes. If detection fails or is invalid, returns original bytes.
    """
    try:
        # Load image from bytes
        nparr = np.frombuffer(image_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if img is None:
            return image_bytes

        h, w = img.shape[:2]
        
        # 1. Try color thresholding for pink/red/orange grid lines
        # Convert to HSV
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        
        # Pink/red grid colors usually fall in these ranges
        # Red has two ranges in HSV (0-12 and 168-180)
        lower_red1 = np.array([0, 30, 50])
        upper_red1 = np.array([15, 255, 255])
        lower_red2 = np.array([165, 30, 50])
        upper_red2 = np.array([180, 255, 255])
        
        mask1 = cv2.inRange(hsv, lower_red1, upper_red1)
        mask2 = cv2.inRange(hsv, lower_red2, upper_red2)
        mask = mask1 | mask2
        
        # Find contours of the grid mask
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        grid_bbox = None
        if contours:
            # Filter contours by size and find the bounding box encompassing the major grid regions
            valid_contours = []
            for c in contours:
                x, y, cw, ch = cv2.boundingRect(c)
                if cw > w * 0.1 or ch > h * 0.1:  # Only count contours that are reasonably large
                    valid_contours.append((x, y, x + cw, y + ch))
            
            if valid_contours:
                min_x = min(pts[0] for pts in valid_contours)
                min_y = min(pts[1] for pts in valid_contours)
                max_x = max(pts[2] for pts in valid_contours)
                max_y = max(pts[3] for pts in valid_contours)
                
                # Add padding
                padding = 10
                min_x = max(0, min_x - padding)
                min_y = max(0, min_y - padding)
                max_x = min(w, max_x + padding)
                max_y = min(h, max_y + padding)
                
                # Make sure the region is at least 30% of the image size
                if (max_x - min_x) > w * 0.3 and (max_y - min_y) > h * 0.3:
                    grid_bbox = (min_x, min_y, max_x - min_x, max_y - min_y)
                    
        # 2. If color thresholding didn't find a grid (e.g. grayscale image/pdf), try morphological line detection
        if not grid_bbox:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            # Binary threshold (invert since we want dark lines to be white on black background for morph ops)
            _, thresh = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY_INV)
            
            # Find horizontal lines
            horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (25, 1))
            detect_horizontal = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, horizontal_kernel, iterations=2)
            
            # Find vertical lines
            vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 25))
            detect_vertical = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, vertical_kernel, iterations=2)
            
            # Combine
            grid = cv2.addWeighted(detect_horizontal, 0.5, detect_vertical, 0.5, 0.0)
            _, grid_thresh = cv2.threshold(grid, 50, 255, cv2.THRESH_BINARY)
            
            contours, _ = cv2.findContours(grid_thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if contours:
                valid_contours = []
                for c in contours:
                    x, y, cw, ch = cv2.boundingRect(c)
                    if cw > w * 0.15 or ch > h * 0.15:
                        valid_contours.append((x, y, x + cw, y + ch))
                
                if valid_contours:
                    min_x = min(pts[0] for pts in valid_contours)
                    min_y = min(pts[1] for pts in valid_contours)
                    max_x = max(pts[2] for pts in valid_contours)
                    max_y = max(pts[3] for pts in valid_contours)
                    
                    padding = 10
                    min_x = max(0, min_x - padding)
                    min_y = max(0, min_y - padding)
                    max_x = min(w, max_x + padding)
                    max_y = min(h, max_y + padding)
                    
                    if (max_x - min_x) > w * 0.3 and (max_y - min_y) > h * 0.3:
                        grid_bbox = (min_x, min_y, max_x - min_x, max_y - min_y)

        # 3. If grid detection still didn't find anything, fall back to crop out standard margins
        # (Usually patient info occupies top 15% of page, and waveforms take up the rest)
        if not grid_bbox:
            min_y = int(h * 0.15)
            max_y = int(h * 0.95)
            min_x = 0
            max_x = w
            grid_bbox = (min_x, min_y, max_x - min_x, max_y - min_y)
            
        # Crop the image
        x, y, cw, ch = grid_bbox
        cropped = img[y:y+ch, x:x+cw]
        
        # Encode back to PNG bytes
        _, encoded_img = cv2.imencode(".png", cropped)
        return encoded_img.tobytes()
        
    except Exception as e:
        print(f"Error in extract_ecg_roi: {e}")
        return image_bytes
