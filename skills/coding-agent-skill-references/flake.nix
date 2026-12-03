{
  description = "coding-agent-skill-references: Coding-agent skill — refer to other skills by bare name in a closing Related skills section, and read a skill's user and project preferences files";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    agent-skills-nix = {
      url = "github:nhooey/agent-skills-nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs =
    { nixpkgs, agent-skills-nix, ... }:
    agent-skills-nix.lib.mkSkillFlake {
      inherit nixpkgs;
      source = import ../../source.nix;
      skillName = "coding-agent-skill-references";
      src = ./.;
      # Ship preferences-section.md, the template SKILL.md links; by default
      # only SKILL.md, references/ and scripts/ are installed.
      extraFiles = [ "[a-z]*.md" ];
    };
}
