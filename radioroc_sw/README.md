# Radioroc_sw

This repository contains the software sources for the Radioroc evaluation board.
Instructions for installing python and libraries can be found here:
*Z:\Computer Resources\SoftwareSystems\Python\python lib*
This project contains a Git submodule for uiroc files.

## Using Git in Visual Studio Code

### Prerequisites

- Generate an SSH key pair and add the public key to Gitlab:
https://docs.gitlab.com/ee/user/ssh.html

### Clone

- In Visual Studio Code, click on "Clone Git repository" and enter the URL of
the remote repository then its name

![VSC Clone](readme/VSC_clone.png)

- To initialize the Git submodule which contains the Uiroc library, open a Git
console in the main folder:

```bash
git submodule init 
git submodule update
```

### Commit

- In the "Source Control" tab of Visual Studio Code, after making the desired
modifications, enter the commit message then click on the button.

![VSC Commit](readme/VSC_commit.PNG)

### Sweater

- To retrieve changes from the remote repository, in the "Source Control" tab,
do the following:

![VSC Pull](readme/VSC_pull.png)

- To recover changes from the uiroc submodule:

```bash
git submodule update
```
