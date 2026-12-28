cmake_minimum_required(VERSION 3.22)
project(Rickhouse VERSION 1.0.0 LANGUAGES C CXX)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_OSX_DEPLOYMENT_TARGET "11.0" CACHE STRING "")
if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
  set(CMAKE_BUILD_TYPE Release)
endif()
# the same arithmetic on every machine and in the browser: no contraction into fused multiply-adds
if(NOT MSVC)
  add_compile_options(-ffp-contract=off)
endif()

# Rootstock, the shared amp framework (header-only). The engine includes it by path, so the tools and the WebAssembly build need no include flag.
add_subdirectory(extern/rootstock)

# the renderer; the reference build (16 times the host rate), what the suite's convergence checks compare with; and the build that can write any node
# of the circuit (tap=...), for the nulls against ngspice
add_executable(rickhouse_cli tools/rickhouse_cli.cpp)
add_executable(rickhouse_cli_ref tools/rickhouse_cli.cpp)
target_compile_definitions(rickhouse_cli_ref PRIVATE RICKHOUSE_OS=16)
add_executable(rickhouse_cli_taps tools/rickhouse_cli.cpp)
target_compile_definitions(rickhouse_cli_taps PRIVATE RICKHOUSE_TAPS=1)

# the renderer with some of the circuit's values scaled, for the suite's checks at other mains voltages and at the parts' tolerance ends:
# a copy of the engine in the build folder whose RickhouseValues.h says NAME = value * factor
function(rickhouse_variant target)
  set(d "${CMAKE_BINARY_DIR}/variants/${target}")
  file(MAKE_DIRECTORY "${d}/tools" "${d}/source/dsp")
  file(GLOB headers RELATIVE "${CMAKE_SOURCE_DIR}" CONFIGURE_DEPENDS source/dsp/*.h)
  foreach(f tools/rickhouse_cli.cpp source/Presets.h ${headers})
    if(NOT f STREQUAL "source/dsp/RickhouseValues.h")
      configure_file("${f}" "${d}/${f}" COPYONLY)
    endif()
  endforeach()
  set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS source/dsp/RickhouseValues.h)
  file(READ source/dsp/RickhouseValues.h v)
  foreach(change ${ARGN})
    string(REGEX MATCH "^([A-Za-z0-9]+)=([0-9.]+)$" ok "${change}")
    set(name "${CMAKE_MATCH_1}")
    set(factor "${CMAKE_MATCH_2}")
    string(REGEX REPLACE "([ ,]${name} = [0-9.e+-]+)([;,])" "\\1 * ${factor}\\2" w "${v}")
    if(NOT ok OR w STREQUAL v)
      message(FATAL_ERROR "rickhouse_variant: no value ${change} to scale")
    endif()
    set(v "${w}")
  endforeach()
  file(CONFIGURE OUTPUT "${d}/source/dsp/RickhouseValues.h" CONTENT "${v}" @ONLY)
  file(CREATE_LINK "${CMAKE_SOURCE_DIR}/extern" "${d}/extern" SYMBOLIC)
  add_executable(${target} "${d}/tools/rickhouse_cli.cpp")
endfunction()
if(NOT WIN32)
  rickhouse_variant(rickhouse_cli_108 kMainsPeak=0.9)
  rickhouse_variant(rickhouse_cli_132 kMainsPeak=1.1)
  # the reservoirs 20 % small, the timing of Sag and of Shade 10 % slow: of the eight ends of these three, the one whose held chord came back most (0.05 dB)
  rickhouse_variant(rickhouse_cli_tol kMainsPeak=0.9 CRESP=0.8 CRESN=0.8 CLOCP=0.8 CLOCN=0.8 CDP2A=1.1 CDP2B=1.1 CENV=1.1)
endif()

enable_testing()
add_executable(rickhouse_tests tests/rickhouse_tests.cpp)
add_test(NAME rickhouse_tests COMMAND rickhouse_tests)
# a setting that can't be read whole is an error, not a render at some other setting
foreach(t "unsplit|gain=10 master=10|not one number" "trailing|gain=10x|not one number" "unknown|volume=5|unknown setting" "range|gain=11|out of range" "move|gian@1=5|unknown knob" "between|clip=2.5|clip is a switch" "between_move|clip@1=2.5|clip is a switch")
  string(REPLACE "|" ";" p "${t}")
  list(GET p 0 name)
  list(GET p 1 arg)
  list(GET p 2 want)
  add_test(NAME cli_strict_${name} COMMAND rickhouse_cli none.f32 none_out.f32 48000 "${arg}")
  set_tests_properties(cli_strict_${name} PROPERTIES PASS_REGULAR_EXPRESSION "${want}")
endforeach()
# the engine's values are the circuit's (needs a Python with numpy and scipy, and ngspice; CI runs it as a step of its own)
set(RICKHOUSE_PYTHON "$ENV{RICKHOUSE_PYTHON}" CACHE STRING "a Python 3.12 or later with numpy and scipy")
if(RICKHOUSE_PYTHON)
  add_test(NAME values_match_the_circuit COMMAND "${RICKHOUSE_PYTHON}" ${CMAKE_SOURCE_DIR}/tools/gen_engine_values.py --check)
endif()

# the plug-in: VST3, AU, CLAP and the standalone app (off for the tools alone: -DRICKHOUSE_PLUGIN=OFF)
option(RICKHOUSE_PLUGIN "Build the plug-in" ON)
if(RICKHOUSE_PLUGIN)
  add_subdirectory(JUCE EXCLUDE_FROM_ALL)
  add_subdirectory(clap-juce-extensions EXCLUDE_FROM_ALL)
  juce_add_plugin(Rickhouse
      COMPANY_NAME "Rickhouse"
      COMPANY_WEBSITE "https://github.com/ClayShentrup/rickhouse"
      BUNDLE_ID com.rickhouse.amp
      PLUGIN_MANUFACTURER_CODE Rckh
      PLUGIN_CODE Rckh
      FORMATS VST3 AU Standalone
      PRODUCT_NAME "Rickhouse"
      DESCRIPTION "An edge-of-breakup guitar amp: JFET and class AB, clean when you play lightly and gritty when you dig in"
      IS_SYNTH FALSE
      NEEDS_MIDI_INPUT FALSE
      NEEDS_MIDI_OUTPUT FALSE
      EDITOR_WANTS_KEYBOARD_FOCUS FALSE
      COPY_PLUGIN_AFTER_BUILD FALSE
      VST3_CATEGORIES Fx Distortion
      AU_MAIN_TYPE kAudioUnitType_Effect
      MICROPHONE_PERMISSION_ENABLED TRUE
      MICROPHONE_PERMISSION_TEXT "The standalone app needs audio input to hear your guitar.")
  set(RICKHOUSE_PLUGIN_SOURCES source/PluginProcessor.cpp source/PluginEditor.cpp)
  target_sources(Rickhouse PRIVATE ${RICKHOUSE_PLUGIN_SOURCES})
  target_compile_definitions(Rickhouse PUBLIC JUCE_WEB_BROWSER=0 JUCE_USE_CURL=0 JUCE_VST3_CAN_REPLACE_VST2=0)
  target_link_libraries(Rickhouse
      PRIVATE juce::juce_audio_utils rootstock::dsp
      PUBLIC juce::juce_recommended_config_flags juce::juce_recommended_lto_flags juce::juce_recommended_warning_flags)
  clap_juce_extensions_plugin(TARGET Rickhouse CLAP_ID "com.rickhouse.amp" CLAP_FEATURES audio-effect distortion mono)
  # the processor and panel without a host: its tests, and the panel's picture
  foreach(t rickhouse_state_tests rickhouse_screenshot)
    juce_add_console_app(${t} PRODUCT_NAME "${t}")
    target_sources(${t} PRIVATE ${RICKHOUSE_PLUGIN_SOURCES})
    target_compile_definitions(${t} PRIVATE JUCE_WEB_BROWSER=0 JUCE_USE_CURL=0 RICKHOUSE_NO_PLUGIN_ENTRY=1)
    target_link_libraries(${t} PRIVATE juce::juce_audio_utils juce::juce_gui_basics PUBLIC juce::juce_recommended_config_flags)
  endforeach()
  target_sources(rickhouse_state_tests PRIVATE tests/state_tests.cpp)
  target_sources(rickhouse_screenshot PRIVATE tools/screenshot.cpp)
  add_test(NAME rickhouse_state_tests COMMAND rickhouse_state_tests)
endif()
