fn main() {
    // Las procedural macros leen los modelos y fixtures locales.
    for path in ["generated/model.tflite", "generated/fixtures.rs", "generated/person_detect.tflite",
        "generated/person_features.rs", "generated/person_reference.rs"] {
        println!("cargo:rerun-if-changed={path}");
    }
}
