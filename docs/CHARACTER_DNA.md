# Character DNA

Character DNA is a versioned parameter record that defines reusable stylized-humanoid identity and proportions.

```json
{
  "version": 1,
  "height": 1.72,
  "body_build": "average",
  "head_ratio": 7.4,
  "shoulder_width": 0.42,
  "skin_color": [0.62, 0.36, 0.23, 1.0],
  "hair_color": [0.07, 0.025, 0.012, 1.0],
  "outfit_color": [0.12, 0.26, 0.56, 1.0],
  "nose_projection": 0.09
}
```

The Phase 5 humanoid builder derives separate body, face, hair and clothing components from these values. The character record maps semantic feature names to stable component IDs. Targeted edits, such as changing `nose_projection`, update only the corresponding nose recipe and DNA value; all unrelated component IDs and revisions are preserved.

This is a component-based stylized construction template, not a claim of production-quality anatomical sculpting. Rigging, skinning, animation, advanced facial features and strand/card hair remain later milestones.
