# 📋 Workflow DSL v2 Grammar Specification

**Version:** 0.1-draft  
**Target:** v1.0 GA Critical Path  
**Parser Decision Deadline:** 5 days from creation  

## 🎯 **Design Objectives**

Define a **declarative DSL** for warehouse vision job orchestration with:
- **PTP synchronization** (≤±1µs precision)
- **Multi-camera coordination** (hardware-triggered capture)
- **Motion control integration** (turntable, linear rails)
- **Batch processing workflows** (360° scans, QA sequences)

## 🏗️ **Core Grammar (EBNF)**

```ebnf
(* Warehouse Vision Workflow DSL v2 *)

workflow_definition = "workflow:", string_literal, 
                     (camera_block | motion_block | sync_block | 
                      processing_block | output_block | conditions_block)* ;

(* Camera Configuration *)
camera_block = "cameras:", camera_list ;
camera_list = camera_def+ ;
camera_def = "-", "id:", string_literal,
            ("position:", position_spec)?,
            ("role:", camera_role)?,
            ("trigger:", trigger_mode)?,
            ("resolution:", resolution_spec)?,
            ("lens:", lens_spec)? ;

camera_role = "master" | "slave" | "reference" | "quality_check" ;
trigger_mode = "hardware" | "software" | "ptp_sync" | "external" ;
position_spec = angle_degrees | coordinate_3d ;
angle_degrees = number, "deg" ;
coordinate_3d = "(", number, ",", number, ",", number, ")" ;

(* Motion Control *)
motion_block = "motion:", motion_system ;
motion_system = turntable_def | linear_def | custom_path ;

turntable_def = "turntable:", 
               ("positions:", number)?,
               ("degrees_per_step:", angle_degrees)?,
               ("settle_time:", duration)?,
               ("acceleration:", number, "deg/s²")?,
               ("max_speed:", number, "deg/s")? ;

linear_def = "linear:",
            ("axis:", ("x" | "y" | "z"))?,
            ("range:", range_spec)?,
            ("step_size:", length_unit)?,
            ("settle_time:", duration)? ;

custom_path = "path:", path_point_list ;
path_point_list = path_point+ ;
path_point = coordinate_3d, ("pause:", duration)? ;

(* Synchronization *)
sync_block = "sync:",
            ("ptp_precision:", precision_spec)?,
            ("trigger_mode:", sync_trigger)?,
            ("offset_correction:", boolean)?,
            ("master_camera:", string_literal)?,
            ("sync_tolerance:", duration)? ;

precision_spec = "±", number, time_unit ;
sync_trigger = "hardware_line" | "ptp_event" | "software_signal" ;
time_unit = "ns" | "µs" | "ms" | "s" ;

(* Processing Pipeline *)
processing_block = "processing:",
                  (filter_stage | ai_model | quality_check)* ;

filter_stage = "filter:",
              ("type:", filter_type)?,
              ("params:", parameter_map)? ;

filter_type = "denoise" | "sharpen" | "color_correct" | "distortion_correct" ;

ai_model = "ai_model:",
          ("name:", string_literal),
          ("version:", version_spec)?,
          ("confidence_threshold:", number)?,
          ("batch_size:", number)? ;

quality_check = "quality:",
               ("min_resolution:", resolution_spec)?,
               ("focus_threshold:", number)?,
               ("lighting_check:", boolean)? ;

(* Output Configuration *)
output_block = "output:",
              ("format:", output_format)?,
              ("naming:", naming_pattern)?,
              ("compression:", compression_spec)?,
              ("metadata:", metadata_options)? ;

output_format = "jpeg" | "png" | "tiff" | "raw" | "batch_zip" ;
naming_pattern = string_literal ; (* Template with {variables} *)
compression_spec = "lossless" | ("quality:", number) ;

(* Conditional Logic *)
conditions_block = "conditions:",
                  condition_rule+ ;

condition_rule = "if:", condition_expr, "then:", action_list ;
condition_expr = quality_condition | motion_condition | time_condition ;
quality_condition = "focus_score", comparison, number ;
motion_condition = "position_reached" | "settle_complete" ;
time_condition = "elapsed_time", comparison, duration ;
comparison = "<" | ">" | "==" | ">=" | "<=" ;

action_list = action+ ;
action = capture_action | move_action | wait_action | abort_action ;
capture_action = "capture:", camera_id_list ;
move_action = "move:", position_spec ;
wait_action = "wait:", duration ;
abort_action = "abort:", string_literal ;

(* Primitives *)
string_literal = '"', character*, '"' ;
number = digit+, (".", digit+)? ;
duration = number, time_unit ;
boolean = "true" | "false" ;
resolution_spec = number, "x", number ;
range_spec = number, "to", number, length_unit ;
length_unit = "mm" | "cm" | "m" | "in" ;
parameter_map = "{", (key_value_pair, ",")*, key_value_pair?, "}" ;
key_value_pair = string_literal, ":", (string_literal | number | boolean) ;
version_spec = number, ".", number, (".", number)? ;
camera_id_list = string_literal, (",", string_literal)* ;
```

## 📝 **Sample Job Specifications**

### **1. Basic 360° Product Scan**
```yaml
workflow: "360_product_scan_basic"

cameras:
  - id: "main_camera"
    position: 0deg
    role: master
    trigger: hardware
    resolution: 4096x3072
    lens: "50mm_macro"

motion:
  turntable:
    positions: 24
    degrees_per_step: 15deg
    settle_time: 500ms
    acceleration: 10deg/s²
    max_speed: 30deg/s

sync:
  ptp_precision: ±1µs
  trigger_mode: hardware_line
  offset_correction: true
  sync_tolerance: 100µs

processing:
  filter:
    type: denoise
    params: {"strength": 0.3, "preserve_edges": true}
  
  quality:
    focus_threshold: 0.85
    lighting_check: true

output:
  format: jpeg
  naming: "{workflow}_{timestamp}_{angle:03d}deg.jpg"
  compression:
    quality: 95
  metadata: true
```

### **2. Multi-Camera Synchronized Capture**
```yaml
workflow: "multi_camera_sync_capture"

cameras:
  - id: "cam_front"
    position: 0deg
    role: master
    trigger: ptp_sync
    resolution: 4096x3072
  
  - id: "cam_side"
    position: 90deg
    role: slave
    trigger: ptp_sync
    resolution: 4096x3072
  
  - id: "cam_back"
    position: 180deg
    role: slave
    trigger: ptp_sync
    resolution: 4096x3072

motion:
  turntable:
    positions: 8
    degrees_per_step: 45deg
    settle_time: 1s

sync:
  ptp_precision: ±500ns
  trigger_mode: ptp_event
  master_camera: "cam_front"
  offset_correction: true

processing:
  ai_model:
    name: "defect_detection_v2.1"
    confidence_threshold: 0.9
    batch_size: 3

output:
  format: batch_zip
  naming: "{workflow}_{timestamp}_pos{position:02d}_{camera_id}.jpg"
  compression: lossless
```

### **3. Conditional Quality Control Workflow**
```yaml
workflow: "adaptive_quality_scan"

cameras:
  - id: "inspection_cam"
    position: (0, 200, 150)  # x,y,z in mm
    role: master
    trigger: hardware

motion:
  custom:
    path:
      - (0, 200, 150)     pause: 800ms
      - (100, 200, 150)   pause: 800ms
      - (200, 200, 150)   pause: 800ms
      - (200, 200, 300)   pause: 1s

processing:
  quality:
    min_resolution: 3840x2160
    focus_threshold: 0.9

conditions:
  - if: focus_score < 0.9
    then:
      - wait: 500ms
      - capture: ["inspection_cam"]
  
  - if: position_reached
    then:
      - capture: ["inspection_cam"]
      - move: (0, 0, 0)  # Return to home

output:
  format: tiff
  naming: "{workflow}_retry_{attempt:02d}_{timestamp}.tiff"
  compression: lossless
```

## 🔧 **Parser Implementation Decision**

### **Recommendation: ANTLR4**

| Criteria | ANTLR4 | pyparsing | Lark |
|----------|--------|-----------|------|
| **Ecosystem** | ✅ Industry standard | 🟡 Python-only | 🟡 Smaller community |
| **Tooling** | ✅ Excellent (IDE, debugger) | 🟡 Basic | 🟡 Good |
| **Performance** | ✅ Fast (C runtime) | ❌ Slower | ✅ Fast |
| **Learning Curve** | ⚠️ Steeper | ✅ Gentle | 🟡 Moderate |
| **Grammar Debugging** | ✅ Visual tools | 🟡 Print debugging | 🟡 Good error messages |
| **Cross-language** | ✅ Yes (Java, Python, C#) | ❌ Python only | ❌ Python only |

**Decision:** **ANTLR4** for production DSL with fallback to **pyparsing** for rapid prototyping.

### **Implementation Phases**

#### **Phase 1: Grammar Foundation (Days 1-3)**
- [ ] Complete EBNF specification  
- [ ] ANTLR4 grammar file (`.g4`)
- [ ] Basic parser generation
- [ ] Unit tests for syntax validation

#### **Phase 2: AST Integration (Days 4-7)**
- [ ] Abstract Syntax Tree (AST) definition
- [ ] Semantic validation (camera ID references, timing constraints)
- [ ] Error handling with line/column information
- [ ] Integration with existing camera/motion APIs

#### **Phase 3: Runtime Execution (Days 8-10)**
- [ ] Workflow execution engine
- [ ] PTP synchronization integration  
- [ ] Motion control coordination
- [ ] Real camera capture testing

## 🧪 **Integration Test Strategy**

### **Test Categories**

#### **1. Grammar Validation Tests**
```python
def test_basic_workflow_parsing():
    dsl = '''
    workflow: "test_scan"
    cameras:
      - id: "cam1"
        role: master
    '''
    ast = parse_workflow(dsl)
    assert ast.workflow_name == "test_scan"
    assert len(ast.cameras) == 1

def test_invalid_syntax_error():
    invalid_dsl = 'workflow: "test" cameras: - id:'  # Missing value
    with pytest.raises(ParseError) as exc_info:
        parse_workflow(invalid_dsl)
    assert "line 1, column" in str(exc_info.value)
```

#### **2. Semantic Validation Tests**
```python
def test_camera_reference_validation():
    dsl = '''
    sync:
      master_camera: "nonexistent_cam"
    cameras:
      - id: "real_cam"
    '''
    with pytest.raises(ValidationError) as exc_info:
        validate_workflow(parse_workflow(dsl))
    assert "Camera 'nonexistent_cam' not found" in str(exc_info.value)

def test_ptp_precision_bounds():
    dsl = '''
    sync:
      ptp_precision: ±10s  # Too loose for warehouse vision
    '''
    with pytest.raises(ValidationError):
        validate_workflow(parse_workflow(dsl))
```

#### **3. Runtime Integration Tests**
```python
@pytest.mark.integration
def test_turntable_motion_execution():
    workflow = parse_workflow(load_sample("360_scan.yml"))
    executor = WorkflowExecutor(workflow)
    
    # Mock hardware for CI testing
    with mock.patch('motion.turntable.move_to') as mock_move:
        executor.run()
        assert mock_move.call_count == 24  # 360° / 15° steps

@pytest.mark.hardware 
def test_ptp_sync_timing():
    """Requires actual PTP grandmaster for timing validation"""
    workflow = parse_workflow(load_sample("multi_cam_sync.yml"))
    
    # This test runs only with --hardware flag
    executor = WorkflowExecutor(workflow)
    result = executor.run()
    
    # Validate ≤±1µs synchronization
    sync_offsets = result.timing_data['ptp_offsets']
    assert all(abs(offset) <= 1e-6 for offset in sync_offsets)
```

## 📊 **Success Metrics**

- [ ] **Grammar freeze**: Complete EBNF within 5 days
- [ ] **Parser selection**: ANTLR4 vs pyparsing decision documented
- [ ] **Syntax coverage**: 100% of sample workflows parse correctly  
- [ ] **Semantic validation**: Camera refs, timing constraints validated
- [ ] **Parse performance**: <100ms for typical workflows
- [ ] **Error quality**: Line/column precision for debugging
- [ ] **API integration**: Connects to existing camera/motion modules

---

## 🎯 **Assignment Ready**

**Recommended Team:**
- **Backend Engineer**: `@rami-backend` (ANTLR4 expertise preferred)
- **QA Engineer**: `@sylvia-qa` (grammar test coverage)
- **DevOps Support**: CI integration for parser validation

**Next Actions:**
1. **Review & approve** this grammar specification
2. **Assign ticket #6** with 10-day deadline
3. **Create grammar test suite** in parallel with parser development
4. **Schedule integration points** with camera/motion APIs

---

**This specification enables the critical path workflow orchestration for Warehouse Vision v1.0 GA.** 🎯 