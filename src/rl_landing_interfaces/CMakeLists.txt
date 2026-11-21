# ROS 2 interface package for the RL landing interface (messages only).
cmake_minimum_required(VERSION 3.8)
project(rl_landing_interfaces)

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(std_msgs REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/RlObservation.msg"
  "msg/RlCommand.msg"
  "msg/RlStatus.msg"
  "msg/RlRequest.msg"
  "msg/LandingTarget.msg"
  DEPENDENCIES std_msgs
)

ament_export_dependencies(rosidl_default_runtime)
ament_package()
