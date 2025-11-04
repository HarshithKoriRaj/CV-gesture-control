"""
Hand Gesture Control System - Mac Version
Controls cursor, volume, and brightness using hand gestures
Optimized for macOS
"""

import cv2
import mediapipe as mp
import pyautogui
import math
import numpy as np
import subprocess
import os

# Initialize MediaPipe
mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils
hands = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=1,
    min_detection_confidence=0.7,
    min_tracking_confidence=0.7
)

# Get screen size
screen_width, screen_height = pyautogui.size()

# Smoothing variables
smooth_factor = 8
prev_x, prev_y = 0, 0

# Frame size for mapping
frame_reduction = 100  # Pixels to reduce from frame edges

def calculate_distance(point1, point2):
    """Calculate Euclidean distance between two points"""
    return math.sqrt((point1.x - point2.x)**2 + (point1.y - point2.y)**2)

def get_volume():
    """Get current system volume (0-100) on Mac"""
    try:
        result = subprocess.run(
            ['osascript', '-e', 'output volume of (get volume settings)'],
            capture_output=True,
            text=True
        )
        return int(result.stdout.strip())
    except:
        return 50

def set_volume(volume_level):
    """Set system volume (0-100) on Mac"""
    try:
        volume_level = max(0, min(100, int(volume_level)))
        subprocess.run(
            ['osascript', '-e', f'set volume output volume {volume_level}'],
            check=False
        )
        return True
    except:
        return False

def get_brightness():
    """Get current screen brightness (0.0-1.0) on Mac"""
    try:
        script = '''
        tell application "System Events"
            tell appearance preferences
                return brightness of first display
            end tell
        end tell
        '''
        result = subprocess.run(
            ['osascript', '-e', script],
            capture_output=True,
            text=True
        )
        # brightness is returned as 0.0 to 1.0
        brightness = float(result.stdout.strip())
        return int(brightness * 100)
    except:
        # Fallback method using brightness utility
        try:
            result = subprocess.run(
                ['brightness', '-l'],
                capture_output=True,
                text=True
            )
            # Parse output to get brightness value
            for line in result.stdout.split('\n'):
                if 'brightness' in line.lower():
                    value = float(line.split()[-1])
                    return int(value * 100)
        except:
            return 50

def set_brightness(brightness_level):
    """Set screen brightness (0-100) on Mac"""
    try:
        brightness_level = max(0, min(100, int(brightness_level)))
        brightness_decimal = brightness_level / 100.0
        
        # Method 1: Using AppleScript (requires accessibility permissions)
        script = f'''
        tell application "System Events"
            tell appearance preferences
                set brightness of first display to {brightness_decimal}
            end tell
        end tell
        '''
        result = subprocess.run(
            ['osascript', '-e', script],
            capture_output=True,
            text=True,
            timeout=2
        )
        
        if result.returncode == 0:
            return True
        
        # Method 2: Fallback to brightness command-line tool if installed
        try:
            subprocess.run(
                ['brightness', str(brightness_decimal)],
                check=False,
                timeout=1
            )
            return True
        except:
            pass
            
        return False
    except:
        return False

def detect_gesture(hand_landmarks, frame_width, frame_height):
    """
    Detect various hand gestures
    Returns: gesture_name, landmarks
    """
    # Get key landmark points
    thumb_tip = hand_landmarks.landmark[mp_hands.HandLandmark.THUMB_TIP]
    index_tip = hand_landmarks.landmark[mp_hands.HandLandmark.INDEX_FINGER_TIP]
    middle_tip = hand_landmarks.landmark[mp_hands.HandLandmark.MIDDLE_FINGER_TIP]
    ring_tip = hand_landmarks.landmark[mp_hands.HandLandmark.RING_FINGER_TIP]
    pinky_tip = hand_landmarks.landmark[mp_hands.HandLandmark.PINKY_TIP]
    
    index_mcp = hand_landmarks.landmark[mp_hands.HandLandmark.INDEX_FINGER_MCP]
    middle_mcp = hand_landmarks.landmark[mp_hands.HandLandmark.MIDDLE_FINGER_MCP]
    ring_mcp = hand_landmarks.landmark[mp_hands.HandLandmark.RING_FINGER_MCP]
    pinky_mcp = hand_landmarks.landmark[mp_hands.HandLandmark.PINKY_MCP]
    
    wrist = hand_landmarks.landmark[mp_hands.HandLandmark.WRIST]
    
    # Check if fingers are extended
    index_extended = index_tip.y < index_mcp.y
    middle_extended = middle_tip.y < middle_mcp.y
    ring_extended = ring_tip.y < ring_mcp.y
    pinky_extended = pinky_tip.y < pinky_mcp.y
    
    # Calculate distances
    thumb_index_distance = calculate_distance(thumb_tip, index_tip)
    thumb_middle_distance = calculate_distance(thumb_tip, middle_tip)
    
    # Gesture 1: Index finger pointing (cursor mode)
    if index_extended and not middle_extended and not ring_extended and not pinky_extended:
        return "cursor", index_tip
    
    # Gesture 2: Index + Middle finger (click)
    elif index_extended and middle_extended and not ring_extended and not pinky_extended:
        return "click", None
    
    # Gesture 3: Thumb + Index pinch (volume control)
    elif thumb_index_distance < 0.05:
        return "volume", (thumb_tip, index_tip)
    
    # Gesture 4: Thumb + Middle pinch (brightness control)
    elif thumb_middle_distance < 0.05:
        return "brightness", (thumb_tip, middle_tip)
    
    # Gesture 5: All fingers extended (pause/neutral)
    elif index_extended and middle_extended and ring_extended and pinky_extended:
        return "neutral", None
    
    # Gesture 6: Fist (right click)
    elif not index_extended and not middle_extended and not ring_extended and not pinky_extended:
        return "right_click", None
    
    return "unknown", None

def main():
    global prev_x, prev_y
    
    # Disable PyAutoGUI fail-safe for smoother operation
    pyautogui.FAILSAFE = False
    
    # Open webcam
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    
    # Variables for click prevention
    click_cooldown = 0
    right_click_cooldown = 0
    
    # Variables for volume/brightness control
    volume_mode = False
    brightness_mode = False
    initial_distance = None
    initial_value = None
    
    print("=" * 60)
    print("Hand Gesture Control Started! (Mac Version)")
    print("=" * 60)
    print("\n📱 Gestures:")
    print("  ☝️  Index finger pointing: Move cursor")
    print("  ✌️  Index + Middle finger: Left click")
    print("  ✊  Fist: Right click")
    print("  🤏  Thumb + Index pinch: Volume control")
    print("  🤌  Thumb + Middle pinch: Brightness control")
    print("  ✋  All fingers extended: Neutral/Pause")
    print("\n⚙️  Tips:")
    print("  • Ensure good lighting for best detection")
    print("  • Keep hand 1-2 feet from camera")
    print("  • Grant accessibility permissions if prompted")
    print("\n❌  Press 'q' to quit")
    print("=" * 60)
    
    # Check for accessibility permissions warning
    print("\n⚠️  Note: Brightness control requires accessibility permissions.")
    print("   Go to: System Preferences > Security & Privacy > Privacy > Accessibility")
    print("   Add Terminal (or your Python IDE) to the list.\n")
    
    while True:
        success, frame = cap.read()
        if not success:
            break
        
        # Flip frame horizontally for mirror effect
        frame = cv2.flip(frame, 1)
        frame_height, frame_width, _ = frame.shape
        
        # Convert to RGB
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # Process frame with MediaPipe
        results = hands.process(rgb_frame)
        
        # Decrease cooldowns
        if click_cooldown > 0:
            click_cooldown -= 1
        if right_click_cooldown > 0:
            right_click_cooldown -= 1
        
        if results.multi_hand_landmarks:
            for hand_landmarks in results.multi_hand_landmarks:
                # Draw hand landmarks
                mp_drawing.draw_landmarks(
                    frame, 
                    hand_landmarks, 
                    mp_hands.HAND_CONNECTIONS,
                    mp_drawing.DrawingSpec(color=(0, 255, 0), thickness=2, circle_radius=2),
                    mp_drawing.DrawingSpec(color=(255, 0, 0), thickness=2)
                )
                
                # Detect gesture
                gesture, data = detect_gesture(hand_landmarks, frame_width, frame_height)
                
                # Display gesture on screen with better styling
                gesture_display = gesture.upper().replace("_", " ")
                cv2.rectangle(frame, (5, 5), (300, 50), (0, 0, 0), -1)
                cv2.putText(frame, f"Gesture: {gesture_display}", (10, 35),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
                
                # Handle cursor movement
                if gesture == "cursor" and data:
                    # Convert normalized coordinates to screen coordinates
                    x = int(np.interp(data.x, [0.1, 0.9], [0, screen_width]))
                    y = int(np.interp(data.y, [0.1, 0.9], [0, screen_height]))
                    
                    # Smooth cursor movement
                    curr_x = prev_x + (x - prev_x) / smooth_factor
                    curr_y = prev_y + (y - prev_y) / smooth_factor
                    
                    # Move cursor
                    pyautogui.moveTo(curr_x, curr_y)
                    prev_x, prev_y = curr_x, curr_y
                    
                    # Reset control modes
                    volume_mode = False
                    brightness_mode = False
                
                # Handle left click
                elif gesture == "click" and click_cooldown == 0:
                    pyautogui.click()
                    click_cooldown = 30  # Cooldown frames
                    cv2.rectangle(frame, (5, 55), (200, 95), (0, 0, 255), -1)
                    cv2.putText(frame, "LEFT CLICK!", (10, 80),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                
                # Handle right click
                elif gesture == "right_click" and right_click_cooldown == 0:
                    pyautogui.rightClick()
                    right_click_cooldown = 30
                    cv2.rectangle(frame, (5, 55), (220, 95), (0, 0, 255), -1)
                    cv2.putText(frame, "RIGHT CLICK!", (10, 80),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                
                # Handle volume control
                elif gesture == "volume" and data:
                    thumb, index = data
                    current_distance = calculate_distance(thumb, index)
                    
                    if not volume_mode:
                        volume_mode = True
                        initial_distance = current_distance
                        initial_value = get_volume()
                    
                    # Map distance to volume (0-100)
                    distance_change = (current_distance - initial_distance) * 500
                    new_volume = int(initial_value + distance_change)
                    new_volume = max(0, min(100, new_volume))
                    
                    if set_volume(new_volume):
                        cv2.rectangle(frame, (5, 55), (280, 95), (255, 0, 0), -1)
                        cv2.putText(frame, f"Volume: {new_volume}%", (10, 80),
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
                        # Draw volume bar
                        bar_width = int((new_volume / 100) * 250)
                        cv2.rectangle(frame, (10, 100), (10 + bar_width, 115), (255, 0, 0), -1)
                        cv2.rectangle(frame, (10, 100), (260, 115), (255, 255, 255), 2)
                    else:
                        cv2.putText(frame, "Volume: Permission needed", (10, 80),
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
                
                # Handle brightness control
                elif gesture == "brightness" and data:
                    thumb, middle = data
                    current_distance = calculate_distance(thumb, middle)
                    
                    if not brightness_mode:
                        brightness_mode = True
                        initial_distance = current_distance
                        initial_value = get_brightness()
                    
                    # Map distance to brightness (0-100)
                    distance_change = (current_distance - initial_distance) * 500
                    new_brightness = int(initial_value + distance_change)
                    new_brightness = max(0, min(100, new_brightness))
                    
                    if set_brightness(new_brightness):
                        cv2.rectangle(frame, (5, 55), (300, 95), (255, 165, 0), -1)
                        cv2.putText(frame, f"Brightness: {new_brightness}%", (10, 80),
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
                        # Draw brightness bar
                        bar_width = int((new_brightness / 100) * 250)
                        cv2.rectangle(frame, (10, 100), (10 + bar_width, 115), (255, 165, 0), -1)
                        cv2.rectangle(frame, (10, 100), (260, 115), (255, 255, 255), 2)
                    else:
                        cv2.rectangle(frame, (5, 55), (400, 95), (0, 0, 255), -1)
                        cv2.putText(frame, "Brightness: Permission needed", (10, 80),
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                
                # Reset control modes for other gestures
                elif gesture in ["click", "right_click", "neutral", "unknown"]:
                    volume_mode = False
                    brightness_mode = False
        else:
            # No hand detected
            cv2.rectangle(frame, (5, 5), (250, 50), (0, 0, 0), -1)
            cv2.putText(frame, "No hand detected", (10, 35),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
        
        # Show frame
        cv2.imshow("Hand Gesture Control - Mac", frame)
        
        # Exit on 'q'
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    
    # Cleanup
    cap.release()
    cv2.destroyAllWindows()
    hands.close()
    print("\n✅ Hand Gesture Control stopped. Goodbye!")

if __name__ == "__main__":
    main()